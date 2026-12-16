-- The God of Chains (titan_layout.add_god_of_chains): brought into the shrine on the titan's back by
-- titan_shrine_door.lua, blind there (so he does not walk out of the open door to the king) while the fog in the door
-- is open - he sees the king only once it has closed behind him (and again after a death of the king opens it).

local SIGHT = 30.0

local fog = nil
local seeing = nil
local faced = false

function OnStart()
    fog = this.world:find("Arena Shrine of Chains Fog")
end

function OnUpdate(deltaTime)
    if not this.enemy or this.enemy.isDormant then return end
    local closed = fog ~= nil and fog.fogGate ~= nil and fog.fogGate.isClosed
    if closed ~= seeing then
        seeing = closed
        this.enemy.sightDistance = closed and SIGHT or 0.0
        -- (the first time: he turns to the king for his intro - "God of Chains Intro" starts as the fog closes; waiting
        -- he stood turned aside, and roared at the wall)
        if closed and not faced then
            faced = true
            local king = this.world:find("Player")
            if king then
                local d = king.transform.position - this.transform.position
                -- (a character faces -Z turned by its yaw: GameplayMath GetYawToFace)
                this.transform.rotation = vec3(0.0, math.deg(math.atan(-d.x, -d.z)), 0.0)
            end
        end
        print("GOD: " .. (closed and "the fog closes, the God of Chains sees the king" or "the God of Chains waits, blind"))
    end
end
