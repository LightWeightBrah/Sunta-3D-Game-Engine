-- The king's raven scouts a boss's arena before the fight (Cautious Hero; plan item 26). On a raven's perch before a
-- fog: near it the king sees "Send the raven [E]"; E plays the scouting flight (a cutscene over the arena, the boss
-- seen from above) and when it ends the raven's report goes into the inventory - its words tell the boss's weak point,
-- and carrying it is a step of the boss's Preparation (the readiness page). Once a game; not while the boss's fog is
-- closed (in the fight) or after he fell
-- The flight is three shots one after the other: it is over when none plays. In the first the raven takes wing: the
-- one sitting on the perch (a child model "<perch> Raven") is swapped for "<perch> Raven Flight" (a hidden model in the
-- world where it sits), which turns its head to "<perch> Raven Way", drops off the crossbar and climbs away to it,
-- beating its wings, while the shot's camera follows it; the next shots are the raven's own eye. When the flight is
-- over the raven is back on its perch

local scouts = {
    ["Raven Perch Warden"] = {
        boss = "Chain Warden",
        cutscene = "Raven Scout Warden",
        item = "raven_report_warden",
        title = "Raven's Report: the Warden's Court",
        text = "The raven circled the court behind the fog. The Warden stands alone among four chained statues and "
            .. "turns slowly, a great blade that no shield turns aside. After his spinning cleave he stands open for "
            .. "a breath - strike his back then. Two idols of the gods on the plains bind their strength to his: break "
            .. "them and he comes to the fight weaker.",
        note = "Scouted: after his spinning cleave, the Warden's back is open",
    },
    ["Raven Perch Abbot"] = {
        boss = "Drowned Abbot",
        cutscene = "Raven Scout Abbot",
        item = "raven_report_abbot",
        title = "Raven's Report: the Abbot's Hall",
        text = "The raven slipped in under the broken vault. The Abbot waits in the flooded hall, his censer burning "
            .. "with the king's own violet fire. He is slow, but the censer swings wide around him - roll through it "
            .. "and strike his back. Two reliquaries of his flock keep the flame for him; break them and he fights "
            .. "weaker.",
        note = "Scouted: roll through the censer's swing, strike the Abbot's back",
    },
}

local reach = 2.2              -- meters from the perch the king can send the raven
-- The take-off in the first shot (seconds from its start): it sits, turning to where it will fly, then leaves and
-- reaches the way point as the shot ends (1.5-1.6 s)
local sitSeconds = 0.4
local flySeconds = 1.15
local turnSeconds = 0.3        -- (turning on the crossbar, before it leaves)
local beatsPerSecond = 5.5     -- wing beats: its wings narrowing and widening, the body rocking with them
local prompt = "Send the raven   [E]"

local scout = nil
local player = nil
local boss = nil
local raven = nil
local flight = nil
local bird = nil               -- the raven that flies (see the top)
local way = nil
local start = nil              -- where the flying raven starts (its seat) and its yaw there
local startYaw = 0.0
local size = 1.0               -- the raven's scale (as on the perch)
local flyTime = 0.0
local isFlying = false
local isDone = false

function OnStart()
    scout = scouts[this.name]
    player = this.world:find("Player")
    if not scout then return end
    boss = this.world:find(scout.boss)
    raven = this.world:find(this.name .. " Raven")
    flight = this.world:find(scout.cutscene)
    bird = this.world:find(this.name .. " Raven Flight")
    way = this.world:find(this.name .. " Raven Way")
    if bird then
        start = bird.transform.position
        startYaw = bird.transform.rotation.y
        size = bird.transform.scale.x
    end
end

local function Smooth(t)
    t = math.max(0.0, math.min(1.0, t))
    return t * t * (3.0 - 2.0 * t)
end

-- The flying raven 'seconds' into the first shot (see the top): its place, its turn, its wings
local function PlaceBird(seconds)
    local target = way.transform.position
    local dx, dz = target.x - start.x, target.z - start.z
    local heading = math.deg(math.atan(dx, dz))
    -- (the shorter way round from its yaw on the perch)
    local turn = (heading - startYaw + 540.0) % 360.0 - 180.0
    local yaw = startYaw + turn * Smooth(seconds / turnSeconds)

    local pitch, roll, span = 0.0, 0.0, 1.0
    local position = vec3(start.x, start.y, start.z)
    if seconds < sitSeconds then
        -- (a crouch before the jump)
        local crouch = Smooth((seconds - (sitSeconds - 0.2)) / 0.2)
        position.y = start.y - 0.04 * crouch
        pitch = 12.0 * crouch
    else
        local t = math.min((seconds - sitSeconds) / flySeconds, 1.0)
        -- (it leaves slowly and gathers speed; it climbs first, then glides on)
        local along = t ^ 1.7
        local climb = 1.0 - (1.0 - t) ^ 2.2
        position = vec3(start.x + dx * along, start.y + (target.y - start.y) * climb, start.z + dz * along)
        local beat = math.sin(seconds * beatsPerSecond * 2.0 * math.pi)
        pitch = -28.0 * (1.0 - t) - 6.0 + 5.0 * beat
        roll = 9.0 * beat
        span = 0.72 + 0.28 * beat
        position.y = position.y + 0.05 * beat
    end
    bird.transform.position = position
    bird.transform.rotation = vec3(pitch, yaw, roll)
    bird.transform.scale = vec3(span * size, size, size)
end

local function LandBird()
    if not bird then return end
    if bird.model then bird.model.isVisible = false end
    bird.transform.position = start
    bird.transform.rotation = vec3(0.0, startYaw, 0.0)
    bird.transform.scale = vec3(size, size, size)
end

local function NearEnough()
    if not player then return false end
    local a = player.transform.position
    local b = this.transform.position
    local dx, dz = a.x - b.x, a.z - b.z
    return dx * dx + dz * dz <= reach * reach
end

local function CanSend()
    if isDone or isFlying or not flight or not player then return false end
    if player.health and player.health.isDead then return false end
    if boss and boss.health and boss.health.isDead then return false end
    if this.world.isCutscenePlaying then return false end
    if player.inventory and player.inventory:has(scout.item) then return false end
    return true
end

function OnUpdate(deltaTime)
    if not scout then return end

    if isFlying then
        if this.world.isCutscenePlaying then
            -- (the first shot: the raven takes wing; after it the shots are its own eye)
            if bird and way and flight.cutscene.isPlaying then
                flyTime = flyTime + deltaTime
                PlaceBird(flyTime)
            elseif bird and bird.model then
                bird.model.isVisible = false
            end
            return
        end
        -- the flight is over (or skipped): the raven is back on its perch and the report in the king's hands
        isFlying = false
        isDone = true
        LandBird()
        if raven and raven.model then raven.model.isVisible = true end
        if player.inventory then player.inventory:add(scout.item, scout.title, scout.text) end
        this.world:note(scout.note)
        this.world:hint("The raven's report is in your inventory [I]; your readiness for each foe on its last page [A]")
        return
    end

    if not CanSend() or not NearEnough() then return end
    this.world:prompt(prompt)
    if Input.isKeyDown(Key.E) then
        isFlying = true
        flyTime = 0.0
        flight.cutscene:play()
        if bird and way and bird.model then
            if raven and raven.model then raven.model.isVisible = false end
            bird.model.isVisible = true
            PlaceBird(0.0)
        end
    end
end
