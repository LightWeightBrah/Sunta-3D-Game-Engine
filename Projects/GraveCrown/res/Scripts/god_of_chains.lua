-- The God of Chains (titan_layout.add_god_of_chains): brought into the shrine on the titan's back by
-- titan_shrine_door.lua, blind there (so he does not walk out of the open door to the king) while the fog in the door
-- is open - he sees the king only once it has closed behind him (and again after a death of the king opens it).

local SIGHT = 30.0
-- Phase two's roar (the boss's Taunt, 2.83 s): he can't be hurt while he roars, and at its height it throws back a king
-- close to him (QA I4: the roar was 107 free damage) - a shockwave of chains and embers round him
local ROAR_SECONDS = 2.6
local ROAR_PEAK = 1.4            -- s into the roar: Taunt's height (as in his intro's beat)
local ROAR_RADIUS = 3.5
local ROAR_PUSH = 3.0            -- meters
local ROAR_DAMAGE = 15.0

-- As the fog closes the king is brought into the room's middle, this far before the god (under the intro's first shot,
-- which shows only the god; on a later try under "God of Chains Intro End", replayed): left in the doorway, the duel
-- was fought with the door wall right behind him - the lock-on camera, 6.7 m behind him, pinned against it and showed
-- only stone or looked down on his head (the QA, 2026-12-16)
local KING_FROM_GOD = 5.5
local RETRY_SHOT = "God of Chains Intro End"

local phase = 1
local roarTime = -1.0            -- seconds into the roar (below 0: none)

local fog = nil
local seeing = nil
local faced = false

-- The king from the doorway into the room, KING_FROM_GOD before the god on the line from the god to the door, facing
-- him (and the god facing the king): the same place and facing on the first entry and on every retry, so the intro's
-- last shot (replayed on a retry) frames them the same - left where he stood when already within 5.5 m, a retry's shot
-- framed his back with the god hidden behind him (the review's I6)
local function BringKingIn(king, isRetry)
    local g = this.transform.position
    local door = fog and fog.transform.position or king.transform.position
    local away = vec3(door.x - g.x, 0.0, door.z - g.z)
    if away:length() < 0.01 then away = vec3(0.0, 0.0, 1.0) end
    away = away:normalized()
    local p = king.transform.position
    king.transform.position = vec3(g.x + away.x * KING_FROM_GOD, p.y + 0.05, g.z + away.z * KING_FROM_GOD)
    -- (a character faces -Z turned by its yaw: GameplayMath GetYawToFace - the king looks back along -away)
    king.transform.rotation = vec3(0.0, math.deg(math.atan(away.x, away.z)), 0.0)
    this.transform.rotation = vec3(0.0, math.deg(math.atan(-away.x, -away.z)), 0.0)
    if king.physicsBody then king.physicsBody.velocity = vec3(0.0, 0.0, 0.0) end
    if isRetry then
        local shot = this.world:find(RETRY_SHOT)
        if shot and shot.cutscene then shot.cutscene:replay() end
    end
    print("GOD: the king is brought into the room's middle")
end

function OnStart()
    fog = this.world:find("Arena Shrine of Chains Fog")
end

local function Roar(deltaTime)
    local now = this.boss and this.boss.phase or 1
    if now ~= phase then
        phase = now
        if now == 2 and this.health and not this.health.isDead then
            roarTime = 0.0
            this.health.isInvulnerable = true
            this.world:burst("Hit Embers", this.transform.position + vec3(0.0, 1.6, 0.0), 60)
            print("GOD: phase two - he roars, unhurt")
        end
    end
    if roarTime < 0.0 then return end
    local before = roarTime
    roarTime = roarTime + deltaTime
    if before < ROAR_PEAK and roarTime >= ROAR_PEAK then
        local at = this.transform.position
        this.world:burst("Hit Embers", at + vec3(0.0, 1.0, 0.0), 160)
        this.world:shakeCamera(0.6)
        local king = this.world:find("Player")
        if king and king.health and not king.health.isDead and not king.health.isInvulnerable then
            local away = king.transform.position - at
            away = vec3(away.x, 0.0, away.z)
            if away:length() < ROAR_RADIUS then
                if away:length() < 0.01 then away = vec3(0.0, 0.0, 1.0) end
                if king.characterActions then king.characterActions:knockBack(away:normalized(), ROAR_PUSH) end
                king.health:damage(ROAR_DAMAGE)
                print("GOD: the roar throws the king back")
            end
        end
    end
    if roarTime >= ROAR_SECONDS then
        roarTime = -1.0
        if this.health then this.health.isInvulnerable = false end
    end
end

function OnUpdate(deltaTime)
    if not this.enemy or this.enemy.isDormant then
        -- (sent home by a death of the king: phase one again, his roar spent)
        phase = 1
        roarTime = -1.0
        return
    end
    Roar(deltaTime)
    local closed = fog ~= nil and fog.fogGate ~= nil and fog.fogGate.isClosed
    if closed ~= seeing then
        seeing = closed
        this.enemy.sightDistance = closed and SIGHT or 0.0
        -- (he turns to the king for his intro - "God of Chains Intro" starts as the fog closes; waiting he stood turned
        -- aside, and roared at the wall)
        if closed then
            local king = this.world:find("Player")
            if king then BringKingIn(king, faced) end
        end
        -- (the first time "God of Chains Intro" plays as the fog closes; later "God of Chains Intro End" is replayed)
        if closed then faced = true end
        print("GOD: " .. (closed and "the fog closes, the God of Chains sees the king" or "the God of Chains waits, blind"))
    end
end
