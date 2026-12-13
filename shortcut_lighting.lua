-- React to modifiers only. Existing keyboard binds are untouched.
local held = {}
local last_mask = 0
local function quote(s)
    return "'" .. s:gsub("'", "'\\''") .. "'"
end
local home = assert(os.getenv("HOME"), "HOME not set")
local base = os.getenv("XDG_CONFIG_HOME")
if not base or base == "" then base = home .. "/.config" end
local script = quote(base .. "/hypr-razer-shortcuts/shortcut_lighting.py")
local function run(args)
    hl.dispatch(hl.dsp.exec_cmd("python3 " .. script .. " " .. args))
end
local modifiers = { [133] = true, [134] = true, [50] = true, [62] = true }
hl.on("input.keyboard.key", function(keycode, timestamp, state)
    if not modifiers[keycode] or (state ~= 0 and state ~= 1) then return end
    held[keycode] = (state == 1)
    local mask = 0
    if held[133] or held[134] then
        mask = (held[50] or held[62]) and 65 or 64
    end
    if mask == last_mask then return end
    last_mask = mask
    run(string.format("event %d %d", mask, timestamp))
end)
local function reset()
    held = {}
    last_mask = 0
    run("reset")
end
hl.on("config.reloaded", reset)
hl.on("hyprland.start", reset)
