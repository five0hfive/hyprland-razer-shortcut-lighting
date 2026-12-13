-- React to modifiers only. Existing keyboard binds are untouched.
local held = {}
local last_mask = 0
local sequence = 0
local function quote(s)
    return "'" .. s:gsub("'", "'\\''") .. "'"
end
local home = assert(os.getenv("HOME"), "HOME not set")
local base = os.getenv("XDG_CONFIG_HOME")
if not base or base == "" then base = home .. "/.config" end
local script = quote(base .. "/hypr-razer-shortcuts/shortcut_lighting.py")
local generation

local function begin()
    if generation then return end
    local proc = io.popen("python3 " .. script .. " begin", "r")
    if not proc then return end
    local value = proc:read("*l")
    local ok = proc:close()
    if ok and value and #value == 32 and value:match("^%x+$") then generation = value end
end
local function run(mask)
    begin()
    if not generation then return end
    sequence = sequence + 1
    hl.dispatch(hl.dsp.exec_cmd(string.format("python3 %s ordered-event %d %s %d",
        script, mask, generation, sequence)))
end
-- Claim the generation at load if the compositor has set up its environment;
-- otherwise the startup or first key callback will retry.
if os.getenv("HYPRLAND_INSTANCE_SIGNATURE") and os.getenv("XDG_RUNTIME_DIR") then
    begin()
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
