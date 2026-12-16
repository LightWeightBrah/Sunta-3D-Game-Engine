-- The door of the shrine on the Earth Titan's shoulders (titan_layout.py, "TitanShrineDoor": a trigger in the doorway).
-- The God of Chains waits inside: his duel comes later (plan item 28). For now the door only says the king got there.

local reached = false

function OnTriggerEnter(other)
    if reached or not other or other.name ~= "Player" then return end
    reached = true
    print("TITAN: the king reached the shrine door (the God of Chains' duel is not built yet)")
    this.world:notify("THE SHRINE OF CHAINS")
end
