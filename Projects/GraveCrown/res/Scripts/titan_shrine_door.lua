-- The door of the shrine on the Earth Titan's shoulders (titan_layout.py, "TitanShrineDoor": a trigger in the doorway).
-- The king reaches it: the God of Chains, waiting unseen far over the valley (dormant), is brought into the shrine,
-- 12.8 m in from the door, and wakes - blind until the fog in the door closes behind the king (god_of_chains.lua).
-- (Lua has no world position of a bone's child: the king's own, in the doorway, places him; the door faces north,
-- the room lies south of it - titan_layout.SHRINE)
-- A death of the king sends the god back to his waiting place, dormant (RespawnSystem): the door is ready again then, so
-- the next try brings him back into the shrine (QA B1: it stayed spent and the duel never came back).

-- (the room is 16 m deep since the shrine's x2.3: he waits 3 m before its back wall, and the king, brought in as the
-- fog closes, stands in its middle 5.5 m before him - god_of_chains.lua; the duel is fought away from the door)
local INTO_ROOM = 12.8

local reached = false

function OnUpdate(deltaTime)
    if not reached then return end
    local god = this.world:find("God of Chains")
    if god and god.enemy and god.enemy.isDormant and not (god.health and god.health.isDead) then
        reached = false
        local glow = this.world:find("Titan Shrine Glow")
        if glow and glow.glowSprite then glow.glowSprite.isVisible = true end
        print("TITAN: the God of Chains is back at his waiting place: the shrine's door is ready again")
    end
end

function OnTriggerEnter(other)
    if reached or not other or other.name ~= "Player" then return end
    reached = true
    this.world:notify("THE SHRINE OF CHAINS")
    -- (the shrine's glow calls from the valley; inside, in the duel, it blinded the camera)
    local glow = this.world:find("Titan Shrine Glow")
    if glow and glow.glowSprite then glow.glowSprite.isVisible = false end
    local god = this.world:find("God of Chains")
    if not god or not god.enemy or (god.health and god.health.isDead) then
        print("TITAN: the king reached the shrine door (no God of Chains)")
        return
    end
    local p = other.transform.position
    god.transform.position = vec3(p.x, p.y + 0.3, p.z - INTO_ROOM)
    if god.physicsBody then god.physicsBody.velocity = vec3(0.0, 0.0, 0.0) end
    god.enemy.sightDistance = 0.0
    god.enemy:wake()
    print("TITAN: the king reached the shrine door: the God of Chains waits inside")
end
