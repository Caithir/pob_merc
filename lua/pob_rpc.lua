-- pob-mcp Lua RPC dispatcher.
--
-- Run via:  luajit pob_rpc.lua <pob_src_path>
-- Speaks newline-delimited JSON-RPC on stdin/stdout.
--
-- Lazy-loads PoB's HeadlessWrapper on the first non-ping call so that the
-- handshake works even if PoB itself is unavailable.

local pob_path = arg[1] or os.getenv("POB_FORK_PATH")
if not pob_path or pob_path == "" then
    io.stderr:write("pob_rpc: POB_FORK_PATH (or argv[1]) required\n")
    os.exit(2)
end

-- Normalise trailing slash
pob_path = pob_path:gsub("[/\\]+$", "")

package.path = table.concat({
    pob_path .. "/?.lua",
    pob_path .. "/lua/?.lua",
    pob_path .. "/../runtime/lua/?.lua",
    package.path,
}, ";")

local ok, dkjson = pcall(require, "dkjson")
if not ok then
    io.stderr:write("pob_rpc: failed to load dkjson from " .. pob_path .. ": " .. tostring(dkjson) .. "\n")
    os.exit(3)
end

-- Hold an exclusive handle to the real stdout for JSON-RPC traffic; any other
-- output (HeadlessWrapper status prints, errors, debug) goes to stderr.
local OUT = io.stdout
OUT:setvbuf("no")
io.stderr:setvbuf("no")

local function emit(obj)
    OUT:write(dkjson.encode(obj) .. "\n")
end

local pob_loaded = false
local upstream_loaded = false

-- Quarantine PoB's own stdout chatter to stderr so it doesn't corrupt JSON.
-- ConPrintf and friends call `print` lazily (e.g. when build.load triggers a
-- new tree version download), so the override must be permanent, not just
-- scoped to HeadlessWrapper bootstrap.
print = function(...)
    local parts = {}
    for i = 1, select("#", ...) do parts[i] = tostring(select(i, ...)) end
    io.stderr:write(table.concat(parts, "\t") .. "\n")
end
io.output(io.stderr)

local function ensure_pob()
    if pob_loaded then return end
    local ok2, err = pcall(dofile, pob_path .. "/HeadlessWrapper.lua")
    if not ok2 then
        error("HeadlessWrapper failed: " .. tostring(err))
    end
    pob_loaded = true
end

------------------------------------------------------------------------------
-- Handlers
--
-- Two layers:
--   1. Built-in handlers below (always present): bridge introspection +
--      file-backed save/load that the upstream API doesn't cover.
--   2. Optional upstream handlers from <POB_FORK_PATH>/API/Handlers.lua, which
--      are merged in after pob.load. They cover stats/items/skills/tree/config.
------------------------------------------------------------------------------
local H = {}

local function deep_keys(t)
    local keys = {}
    for k in pairs(t) do keys[#keys + 1] = k end
    table.sort(keys)
    return keys
end

H.ping = function(_)
    return {
        pong = true,
        pob_loaded = pob_loaded,
        upstream_loaded = upstream_loaded,
        pob_path = pob_path,
    }
end

H["pob.load"] = function(_)
    ensure_pob()
    return { ok = true, pob_loaded = true, methods = deep_keys(H) }
end

H.list_methods = function(_)
    return deep_keys(H)
end

local CLASS_IDS = {
    Scion = 0, Marauder = 1, Ranger = 2, Witch = 3,
    Duelist = 4, Templar = 5, Shadow = 6,
}

H["build.new"] = function(params)
    ensure_pob()
    local class_arg = params and params.class_name
    local ascend_arg = params and params.ascendancy
    if _G.newBuild then _G.newBuild() end
    if build and build.spec and build.spec.SelectClass then
        local class_id
        if type(class_arg) == "number" then
            class_id = class_arg
        elseif type(class_arg) == "string" and CLASS_IDS[class_arg] then
            class_id = CLASS_IDS[class_arg]
        end
        if class_id and class_id ~= 0 then
            -- Skip when 0/Scion: that's the default newBuild() state.
            build.spec:SelectClass(class_id)
        end
        -- Ascendancy: number = direct id; string = look up in current class.
        if ascend_arg and ascend_arg ~= "None" and build.spec.SelectAscendClass then
            local ascend_id
            if type(ascend_arg) == "number" then
                ascend_id = ascend_arg
            elseif type(ascend_arg) == "string" and build.spec.curClass and build.spec.curClass.classes then
                for id, info in pairs(build.spec.curClass.classes) do
                    if info.name == ascend_arg then ascend_id = id; break end
                end
            end
            if ascend_id then build.spec:SelectAscendClass(ascend_id) end
        end
    end
    return {
        class = build.spec and build.spec.curClassName or nil,
        ascendancy = build.spec and build.spec.curAscendClassName or nil,
    }
end

H["build.load"] = function(params)
    ensure_pob()
    if not params or not params.path then
        error("build.load requires params.path")
    end
    local f, ferr = io.open(params.path, "r")
    if not f then error("could not open " .. params.path .. ": " .. tostring(ferr)) end
    local xml = f:read("*a")
    f:close()
    if not _G.loadBuildFromXML then error("loadBuildFromXML not available") end
    _G.loadBuildFromXML(xml, params.path)
    return H["build.info"](nil)
end

H["build.import_xml"] = function(params)
    ensure_pob()
    if not params or type(params.xml) ~= "string" or params.xml == "" then
        error("build.import_xml requires params.xml (non-empty string)")
    end
    if not _G.loadBuildFromXML then error("loadBuildFromXML not available") end
    -- Persist to a temp file under the PoB build dir so any code path that
    -- looks at build.dbFileName has a real path to point at.
    local tmp_name = "pob_mcp_import_" .. tostring(os.time()) .. "_" .. tostring(math.random(1, 1e6)) .. ".xml"
    local tmp_path = pob_path .. "/Builds/" .. tmp_name
    local f, ferr = io.open(tmp_path, "w")
    if not f then
        -- Fall back to os.tmpname() if the Builds dir isn't writable.
        tmp_path = os.tmpname()
        f, ferr = io.open(tmp_path, "w")
        if not f then error("could not open temp file: " .. tostring(ferr)) end
    end
    f:write(params.xml)
    f:close()
    _G.loadBuildFromXML(params.xml, tmp_path)
    local info = H["build.info"](nil)
    if type(info) == "table" then
        info.imported_from = tmp_path
        info.bytes = #params.xml
    end
    return info
end

H["build.save"] = function(params)
    ensure_pob()
    if not params or not params.path then
        error("build.save requires params.path")
    end
    -- Prefer upstream export if available (handles all subtabs cleanly).
    local xml
    if _UPSTREAM and _UPSTREAM.export_build_xml then
        local out, err = _UPSTREAM.export_build_xml()
        if not out then error("export_build_xml failed: " .. tostring(err)) end
        xml = out
    elseif build and build.SaveDBFile then
        build.dbFileName = params.path
        build:SaveDBFile()
        return { saved_to = params.path }
    else
        error("no save mechanism available")
    end
    local f, ferr = io.open(params.path, "w")
    if not f then error("could not write " .. params.path .. ": " .. tostring(ferr)) end
    f:write(xml)
    f:close()
    return { saved_to = params.path, bytes = #xml }
end

H["build.info"] = function(_)
    ensure_pob()
    local info = {}
    if _UPSTREAM and _UPSTREAM.get_build_info then
        local upstream, err = _UPSTREAM.get_build_info()
        if upstream then info = upstream
        elseif err then error(err) end
    end
    -- Fall back to spec values when buildClassName isn't populated yet (common
    -- for in-memory builds created via build.new before a save+load cycle).
    if not info.className and build and build.spec then
        info.className = build.spec.curClassName
    end
    if not info.ascendClassName and build and build.spec then
        info.ascendClassName = build.spec.curAscendClassName
    end
    info.level = info.level or (build and build.characterLevel)
    info.main_skill_index = build and build.mainSocketGroup
    return info
end

------------------------------------------------------------------------------
-- Upstream handler integration
--
-- After ensure_pob() succeeds, attempt to load API/Handlers.lua + BuildOps.lua
-- from POB_FORK_PATH and merge handlers we don't already define. Also keep a
-- direct reference to BuildOps as _UPSTREAM so our own handlers (e.g. save)
-- can reuse it.
------------------------------------------------------------------------------
local UPSTREAM_ATTEMPTED = false
_UPSTREAM = nil

-- Envelope unwrap rule for upstream handlers:
--   Upstream returns `{ ok = true/false, <payload keys...> }`.
--   We strip the `ok` flag, then:
--     * 0 remaining keys -> return `{ ok = true }` (acknowledgement).
--     * 1 remaining key  -> unwrap and return that single value directly,
--                            so callers see the payload, not a dict wrapper.
--     * 2+ keys          -> return the stripped table as-is.
local function unwrap_envelope(res)
    local payload = {}
    local count = 0
    for k, v in pairs(res) do
        if k ~= "ok" then payload[k] = v; count = count + 1 end
    end
    if count == 0 then return { ok = true } end
    if count == 1 then
        for _, v in pairs(payload) do return v end
    end
    return payload
end

local function load_upstream()
    if UPSTREAM_ATTEMPTED then return end
    UPSTREAM_ATTEMPTED = true
    local ok_ops, ops = pcall(require, "API.BuildOps")
    if not ok_ops then
        local ok2, ops2 = pcall(dofile, pob_path .. "/API/BuildOps.lua")
        if ok2 then ops = ops2 else ops = nil end
    end
    if ops then _UPSTREAM = ops end
    local ok_h, mod = pcall(require, "API.Handlers")
    if not ok_h then
        local ok2, mod2 = pcall(dofile, pob_path .. "/API/Handlers.lua")
        if ok2 then mod = mod2 else
            io.stderr:write("pob_rpc: upstream API.Handlers not loaded: " .. tostring(mod2) .. "\n")
            return
        end
    end
    if not (mod and mod.handlers) then
        io.stderr:write("pob_rpc: upstream API.Handlers has no handlers table\n")
        return
    end
    for name, fn in pairs(mod.handlers) do
        if H[name] == nil then
            -- Wrap to translate upstream envelope (`{ok=true/false, ...}`) into
            -- raised errors / unwrapped payloads.
            H[name] = function(params)
                local res = fn(params or {})
                if type(res) == "table" then
                    if res.ok == false then
                        error(tostring(res.error or "upstream handler returned error"))
                    end
                    if res.ok == true then
                        return unwrap_envelope(res)
                    end
                end
                return res
            end
        end
    end
    upstream_loaded = true
end

-- Hook ensure_pob to load upstream after PoB initialisation.
local _ensure_pob_inner = ensure_pob
ensure_pob = function()
    _ensure_pob_inner()
    load_upstream()
end

------------------------------------------------------------------------------
-- RPC loop
------------------------------------------------------------------------------

-- Banner so the parent knows we're alive.
emit({ event = "ready", protocol = 1 })

while true do
    local line = io.read("*l")
    if not line then break end
    if #line > 0 then
        local req, _, perr = dkjson.decode(line)
        if perr or type(req) ~= "table" then
            emit({ error = { code = -32700, message = "parse error: " .. tostring(perr) } })
        else
            local handler = H[req.method]
            if not handler then
                emit({
                    id = req.id,
                    error = { code = -32601, message = "method not found: " .. tostring(req.method) },
                })
            else
                local ok2, result = pcall(handler, req.params)
                if ok2 then
                    emit({ id = req.id, result = result })
                else
                    emit({ id = req.id, error = { code = -32000, message = tostring(result) } })
                end
            end
        end
    end
end
