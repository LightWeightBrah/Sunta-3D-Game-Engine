-- A boss's second drop: the material the king's weapon drinks (plan item 25). The engine's Loot Drop of these bosses
-- already leaves their book (build_scene.add_books), and an enemy has one Loot Drop - so the material's pickup
-- template (build_scene.add_weapon_forms, far below the world) is copied here as the boss dies, a step aside from the
-- book. Once: not again if the king carries it already

local templates = {
    ["Drowned Abbot"] = { template = "Loot Drowned Censer Chain", item = "drowned_censer_chain" },
    ["Chain Warden"]  = { template = "Loot Warden's Broken Link", item = "wardens_broken_link" },
}
local aside = 1.1          -- meters from where it fell (the book lies there)

local drop = nil
local player = nil
local hasDropped = false

function OnStart()
    drop = templates[this.name]
    player = this.world:find("Player")
end

function OnUpdate(deltaTime)
    if hasDropped or not drop or not this.health or not this.health.isDead then return end
    hasDropped = true
    if player and player.inventory and player.inventory:has(drop.item) then return end
    local here = this.transform.position
    this.world:spawn(drop.template, vec3(here.x + aside, here.y + 0.1, here.z))
end
