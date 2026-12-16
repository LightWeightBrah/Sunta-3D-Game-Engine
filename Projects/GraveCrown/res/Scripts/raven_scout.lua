-- The king's raven scouts a boss's arena before the fight (Cautious Hero; plan item 26). On a raven's perch before a
-- fog: near it the king sees "Send the raven [E]"; E plays the scouting flight (a cutscene over the arena, the boss
-- seen from above) and when it ends the raven's report goes into the inventory - its words tell the boss's weak point,
-- and carrying it is a step of the boss's Preparation (the readiness page). Once a game; not while the boss's fog is
-- closed (in the fight) or after he fell
-- The raven on the perch (a child model named "<perch> Raven") is hidden from the flight's second shot (it took wing in
-- the first) and comes back after. The flight is three shots one after the other: it is over when none plays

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
local prompt = "Send the raven   [E]"

local scout = nil
local player = nil
local boss = nil
local raven = nil
local flight = nil
local wings = nil              -- the flight's second shot: the raven has left its perch
local isFlying = false
local isDone = false

function OnStart()
    scout = scouts[this.name]
    player = this.world:find("Player")
    if not scout then return end
    boss = this.world:find(scout.boss)
    raven = this.world:find(this.name .. " Raven")
    flight = this.world:find(scout.cutscene)
    wings = this.world:find(scout.cutscene .. " Flight")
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
        if wings and wings.cutscene.isPlaying and raven and raven.model then raven.model.isVisible = false end
        if this.world.isCutscenePlaying then return end
        -- the flight is over (or skipped): the raven is back on its perch and the report in the king's hands
        isFlying = false
        isDone = true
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
        flight.cutscene:play()
    end
end
