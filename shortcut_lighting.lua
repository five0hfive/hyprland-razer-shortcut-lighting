-- React to modifiers only. Existing keyboard binds are untouched.
local held = {}
local last_mask = 0
local sequence = 0
local function quote(s)
    return "'" .. s:gsub("'", "'\\''") .. "'"
end
local home = assert(os.getenv("HOME"), "HOME not set")
local base = os.getenv("XDG_CONFIG_HOME")
if not base or base:sub(1, 1) ~= "/" then base = home .. "/.config" end
local script = quote(base .. "/hypr-razer-shortcuts/shortcut_lighting.py")

-- The same compositor process owns each reload. Its CPU clock is monotonic
-- across those reloads, and the helper stores state per compositor instance.
-- Do not run a synchronous subprocess inside the compositor's input callback.
local epoch = math.floor(os.clock() * 1000000 + 0.5)
local function run(mask)
    sequence = sequence + 1
    hl.dispatch(hl.dsp.exec_cmd(string.format("python3 %s sequence-event %d %d %d",
        script, mask, epoch, sequence)))
end

local modifiers = { [133] = true, [134] = true, [50] = true, [62] = true }
hl.on("input.keyboard.key", function(keycode, _, state)
    if not modifiers[keycode] or (state ~= 0 and state ~= 1) then return end
    held[keycode] = (state == 1)
    local mask = 0
    if held[133] or held[134] then
        mask = (held[50] or held[62]) and 65 or 64
    end
    if mask == last_mask then return end
    last_mask = mask
    run(mask)
end)
local function reset()
    held = {}
    last_mask = 0
    run(0)
end
hl.on("config.reloaded", reset)
hl.on("hyprland.start", reset)
