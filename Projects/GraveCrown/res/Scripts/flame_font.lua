-- A font of the gods' fire in the sunken monastery's reliquary (build_scene.flame_font): while the king is near, every
-- few seconds it throws the fire pillar 'Monastery Font Fire' up out of itself - a violet glow warns for its fuse
-- (1.1 s), then it bursts and burns whoever stands within its reach. The fonts of a room take turns (the number in
-- the name sets the turn), so there is always a way between them for one who watches

local projectile = "Monastery Font Fire"
local cycle = 3.3          -- seconds between two pillars of one font
local turn = 1.1           -- seconds between the fonts' turns
local wakeDistance = 14.0  -- the king is this near (meters)

local clock = 0.0
local player = nil

function OnStart()
    player = this.world:find("Player")
    local number = tonumber(string.match(this.name, "%d+")) or 0
    clock = -number * turn
end

function OnUpdate(deltaTime)
    if not player then return end
    local here = this.transform.position
    local there = player.transform.position
    if vec3(there.x - here.x, 0.0, there.z - here.z):length() > wakeDistance then
        clock = clock % cycle
        return
    end
    local before = clock
    clock = clock + deltaTime
    if before < cycle and clock >= cycle then
        clock = clock - cycle
        this.world:launch(projectile, this, vec3(here.x, here.y + 0.05, here.z), vec3(0.0, 0.0, 1.0))
    end
end
