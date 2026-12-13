-- Run with Lua 5.4 after setting XDG_CONFIG_HOME (or with texlua).
local hooks, queued = {}, {}
hl = { on = function(name, fn) hooks[name] = fn end,
       dsp = {exec_cmd = function(command) return command end},
       dispatch = function(command) table.insert(queued, command) end }
io.popen = function() error("Input callbacks must not launch a blocking helper") end
local clock_value = 10
os.clock = function() return clock_value end
local function run(index)
    assert(os.execute(assert(table.remove(queued, index))))
end
local file = os.getenv("XDG_CONFIG_HOME") .. "/hypr-razer-shortcuts/shortcut_lighting.lua"
dofile(file)
local keyboard = hooks["input.keyboard.key"]
local old_reset = hooks["config.reloaded"]
hooks["hyprland.start"](); run(1)
keyboard(133, 100, 1); keyboard(50, 101, 1)
keyboard(50, 102, 0); keyboard(133, 103, 0)
for i = 1, 4 do run(1) end
keyboard(133, 104, 1); keyboard(133, 104, 0)
run(2); run(1)
keyboard(133, 105, 1); old_reset()
clock_value = 11
dofile(file)
hooks["config.reloaded"]()
keyboard = hooks["input.keyboard.key"]
keyboard(134, 1, 1)
run(3); run(3)
run(1); run(1)
old_reset(); run(1)
keyboard(134, 2, 0); run(1)
assert(#queued == 0)
