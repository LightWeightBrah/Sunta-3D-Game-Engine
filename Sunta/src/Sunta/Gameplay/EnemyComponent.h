#pragma once

#include <memory>
#include <vector>
#include <glm/glm.hpp>

#include "ECS/ComponentLayout.h"
#include "Core/EngineAssets.h"

namespace Sunta
{

class EnemyStateMachine;

// What every enemy has, whatever kind it is: its senses and its state machine
//
// The kind of the enemy is a second component next to this one (Melee Enemy: a sword fighter, more kinds later),
// it brings the states that make the behaviour. Without a kind the enemy only has the basic states:
// Idle (stands still) and Dead (see BaseEnemyStates.h)
//
// A Lua script can add its own states or replace any state by name, so a new behaviour doesn't need C++:
//     this.enemy:addState("Idle", { update = function(enemy, deltaTime) ... return "Chase" end })
// (see the Enemy bindings in LuaBindings.cpp for everything a state can ask and do)
//
// With 'startsDormant' the enemy is not there until it is called: hidden, it doesn't think, nothing hurts it and it
// can't be locked on to. A script wakes it (a boss summoning help): move it where it should appear, then
// ally.enemy:wake(). Its body still stands where the scene has it, so place it out of the way (outside the arena)
//
// Needs a Character Controller that is not player controlled (the enemy walks with it), Character Actions (to attack)
// and Lock On (to face the player). Add Component > Enemy adds the missing ones
struct EnemyComponent
{
	// Limits of the sliders in the Inspector
	static constexpr float MaxDistance = 100.0f;

	// What the enemy notices: the player in front of it within 'sightDistance' (and not behind a wall),
	// or anywhere closer than 'hearingDistance'
	float sightDistance     = 12.0f;
	float sightAngleDegrees = 75.0f; // to each side of where it looks
	float hearingDistance   = 3.0f;
	float eyeHeight         = 1.5f;

	bool startsDormant = false;
	// Busy before the fight (VISUAL_ALIVE_STUDY #11): while it waits at its home unaware, it kneels in its Rest
	// animation (praying at a grave, keeping vigil) and notices the player only within 'restSightFactor' of its senses;
	// when it does, it gets up (its Stand Up animation) and comes. Back home after a fight it kneels again
	bool  startsResting   = false;
	float restSightFactor = 0.5f;

	// Noticing takes a while (stealth): an unaware enemy that sees the player grows its awareness (0..1) over about
	// 'noticeSeconds' - faster the nearer the player is, at once inside 'hearingDistance' - and fights only when it is
	// full. Halfway it turns to look (suspicious: a "?" over its head, filling as it grows); full, a "!" and the fight.
	// Out of sight its awareness falls back over 'forgetSeconds'. 0 = it notices the moment it sees (as before)
	float noticeSeconds = 0.0f;
	float forgetSeconds = 4.0f;

	// A patrol: while unaware it walks these points of the world in turn and back to where it started, pausing
	// 'patrolPauseSeconds' at each (it stops to look when suspicious; after a fight it goes home and walks on). Empty = it stands
	std::vector<glm::vec3> patrolPoints;
	float patrolPauseSeconds = 2.0f;

	// On the player's side (a summoned ally, as Elden Ring's spirit ashes): it fights the nearest enemy it sees and,
	// with none about, keeps near the player; the enemies fight it too, the nearest of it and the player. Its body
	// should be on the player's collision layer and its weapon on the player's hitbox layer (see SummonComponent)
	bool isAlly = false;

	// Which side of the player an ally keeps (-1 left, 1 right; set when it is called). Not saved with the scene
	float allySide = 1.0f;

	// ========== Filled while the game plays, not saved with the scene ==========

	std::shared_ptr<EnemyStateMachine> stateMachine;

	// Waiting to be called (see 'startsDormant')
	bool isDormant = false;
	// Kneeling in its rest now (see 'startsResting'). Not saved with the scene
	bool isResting = false;

	// How near it is to noticing the player (see 'noticeSeconds'), and how long its "!" still shows. Not saved
	float awareness        = 0.0f;
	float alertMarkSeconds = 0.0f;
	// The patrol point it walks to now (0 = its home, then the 'patrolPoints'). Not saved
	int patrolIndex = 0;
	// A neighbour noticed the player and called out: it joins the fight. Not saved
	bool isAlarmed = false;

	// Where it stood when the game started (it walks back there when it loses the player)
	glm::vec3 homePosition = glm::vec3(0.0f);
	float     homeYawDegrees = 0.0f;

	// Time left until the next attack is allowed (set by the states of the enemy's kind)
	float attackCooldownLeft = 0.0f;

	// Time left until it may dodge again (set by the states of the enemy's kind)
	float dodgeCooldownLeft = 0.0f;

	static void RegisterToInspector()
	{
		InspectorComponentRegistry::RegisterComponent<EnemyComponent>("Enemy", EngineAssets::Icons::StateMachine,
			{
				ADD_PROPERTY_RANGED(EnemyComponent, sightDistance,     PropertyDataType::Float, 0.0f, MaxDistance),
				ADD_PROPERTY_RANGED(EnemyComponent, sightAngleDegrees, PropertyDataType::Float, 0.0f, 180.0f),
				ADD_PROPERTY_RANGED(EnemyComponent, hearingDistance,   PropertyDataType::Float, 0.0f, MaxDistance),
				ADD_PROPERTY_RANGED(EnemyComponent, eyeHeight,         PropertyDataType::Float, 0.0f, 5.0f),
				ADD_PROPERTY(EnemyComponent, startsDormant, PropertyDataType::Bool),
				ADD_PROPERTY(EnemyComponent, startsResting, PropertyDataType::Bool),
				ADD_PROPERTY_RANGED(EnemyComponent, restSightFactor, PropertyDataType::Float, 0.0f, 1.0f),
				ADD_PROPERTY_RANGED(EnemyComponent, noticeSeconds, PropertyDataType::Float, 0.0f, 10.0f),
				ADD_PROPERTY_RANGED(EnemyComponent, forgetSeconds, PropertyDataType::Float, 0.0f, 30.0f),
				ADD_PROPERTY(EnemyComponent, isAlly, PropertyDataType::Bool)
			});
	}
};

}
