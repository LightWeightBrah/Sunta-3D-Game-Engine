-- A font of the gods' fire in the sunken monastery's reliquary (build_scene.flame_font): while the king is near, every
-- few seconds it throws the fire pillar 'Monastery Font Fire' up out of itself - a violet glow warns for its fuse
-- (1.1 s), then it bursts and burns whoever stands within its reach. The fonts of a room take turns (the number in
-- the name sets the turn), so there is always a way between them for one who watches

local projectile = "Monastery Font Fire"
local cycle = 3.3          -- seconds between two pillars of one font
local turn = 1.1           -- seconds between the fonts' turns
local wakeDistance = 14.0  -- the king is this near (meters)

local warnBefore = 0.6     -- seconds before it fires its floor ring flares (and again as it fires: the pillar's fuse)

local clock = 0.0
local player = nil
local ring = nil

function OnStart()
    player = this.world:find("Player")
    local number = tonumber(string.match(this.name, "%d+")) or 0
    clock = -number * turn
    -- (the QA, 2026-12-14: no warning one could read in a fight) a bright ring on the floor, the fire's reach
    ring = this:findChild(this.name .. " Ring")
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
    if ring and before < cycle - warnBefore and clock >= cycle - warnBefore then
        ring.particles:burst(220)
    end
    if before < cycle and clock >= cycle then
        if ring then ring.particles:burst(160) end
        clock = clock - cycle
        this.world:launch(projectile, this, vec3(here.x, here.y + 0.05, here.z), vec3(0.0, 0.0, 1.0))
    end
end
