-- MeshDeck Stopwatch: offline, no data permissions.
local running, started, elapsed = false, 0, 0
local function value()
  if running then return elapsed + (device.time() - started) % 4294967296 end
  return elapsed
end
local function draw()
  local n = math.floor(value() / 100)
  screen.label(1, 94, 65, string.format("%02d:%02d.%d", math.floor(n / 600), math.floor(n / 10) % 60, n % 10), 0xffffff)
  screen.label(4, 43, 151, running and "PAUSE" or "START", 0xffffff)
  screen.label(7, 94, 97, running and "RUNNING" or (elapsed > 0 and "PAUSED" or "READY"),
    running and 0x30d158 or 0x95a4b8)
end
function on_open()
  screen.label(6, 105, 25, "Stopwatch", 0x5ac8fa)
  screen.box(2, 20, 135, 132, 48, 0x135b79, 8)
  screen.box(3, 168, 135, 132, 48, 0x43434b, 8)
  screen.label(5, 205, 151, "RESET", 0xffffff)
  draw()
end
function on_tick(dt)
  if running then draw() end
end
function on_touch(x, y)
  if y < 135 or y > 183 then return end
  if x >= 20 and x <= 152 then
    if running then elapsed = value(); running = false
    else started = device.time(); running = true end
  elseif x >= 168 and x <= 300 then
    elapsed = 0
    if running then started = device.time() end
  end
  draw()
end
