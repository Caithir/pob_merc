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
local function ensure_pob()
    if pob_loaded then return end
    -- Quarantine PoB's own stdout chatter to stderr so it doesn't corrupt JSON.
    local _print = print
    print = function(...)
        local parts = {}
        for i = 1, select("#", ...) do parts[i] = tostring(select(i, ...)) end
        io.stderr:write(table.concat(parts, "\t") .. "\n")
    end
    io.output(io.stderr)
    local ok2, err = pcall(dofile, pob_path .. "/HeadlessWrapper.lua")
    print = _print
    if not ok2 then
        error("HeadlessWrapper failed: " .. tostring(err))
    end
    pob_loaded = true
end

------------------------------------------------------------------------------
-- Handlers
------------------------------------------------------------------------------
local H = {}

H.ping = function(_)
    return { pong = true, pob_loaded = pob_loaded, pob_path = pob_path }
end

H["pob.load"] = function(_)
    ensure_pob()
    return { ok = true, pob_loaded = true }
end

H["build.new"] = function(params)
    ensure_pob()
    local class_name = params and params.class_name or "Scion"
    local ascendancy = params and params.ascendancy or "None"
    -- main:LoadBuildFromXML reuses the new-build path when given a minimal xml.
    -- Simpler: rely on build.Init.
    build:Init(false, "Untitled", nil)
    if build.spec and build.spec.SelectClass then
        build.spec:SelectClass(class_name)
        if ascendancy and ascendancy ~= "None" and build.spec.SelectAscendClass then
            build.spec:SelectAscendClass(ascendancy)
        end
    end
    return {
        class = build.spec and build.spec.curClassName or class_name,
        ascendancy = build.spec and build.spec.curAscendClassName or ascendancy,
    }
end

H["build.load"] = function(params)
    ensure_pob()
    if not params or not params.path then
        error("build.load requires params.path")
    end
    build:Init(false, params.path)
    build:LoadDBFile(params.path, true)
    return H["build.info"](nil)
end

H["build.save"] = function(params)
    ensure_pob()
    if not params or not params.path then
        error("build.save requires params.path")
    end
    build.dbFileName = params.path
    build:SaveDBFile()
    return { saved_to = params.path }
end

H["build.info"] = function(_)
    ensure_pob()
    return {
        class = build.spec and build.spec.curClassName or nil,
        ascendancy = build.spec and build.spec.curAscendClassName or nil,
        level = build.characterLevel,
        main_skill_index = build.mainSocketGroup,
    }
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
