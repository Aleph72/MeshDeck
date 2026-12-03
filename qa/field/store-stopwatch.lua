-- Run using the same Lua interpreter sources as MeshDeck with mock display and time.
local time, labels = 100, {}
device = {time = function() return time end}
screen = {label = function(id, x, y, text, color) labels[id] = text end,
          box = function(...) end}
dofile(arg[1])
on_open()
assert(labels[1] == "00:00.0" and labels[4] == "START")
on_touch(60, 160)
time = 1350
on_tick(33)
assert(labels[1] == "00:01.2" and labels[4] == "PAUSE")
on_touch(60, 160)
time = 4000
on_tick(33)
assert(labels[1] == "00:01.2" and labels[4] == "START")
on_touch(60, 160)
time = 4750
on_tick(33)
assert(labels[1] == "00:02.0")
on_touch(210, 160)
assert(labels[1] == "00:00.0")
time = 4850
on_tick(33)
assert(labels[1] == "00:00.1")
print("Stopwatch start/pause/resume/reset: PASS")
