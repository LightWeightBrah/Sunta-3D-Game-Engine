#pragma once
#include <memory>
#include <glm/glm.hpp>
#include <glm/gtc/quaternion.hpp>
#include <sol/sol.hpp>
#include "ComponentLayout.h"

#include "Core/EngineAssets.h"
#include "Core/Log.h"
#include "Renderer/LightingCommon.h"
#include "Scripting/ScriptingEngine.h"
#include "Core/ResourceManager.h"
#include "Animation/Animator.h"
#include "Physics/CollisionShapes.h"
#include "Physics/CollisionLayers.h"
#include "ECS/Entity.h"
#include "Utilities/MathUtilities.h"
#include "Audio/AudioSourceComponent.h"
#include "Gameplay/BonfireComponent.h"
#include "Gameplay/BossComponent.h"
#include "Effects/ParticleEmitterComponent.h"
#include "Effects/WeaponTrailComponent.h"
#include "Effects/EnvironmentComponent.h"
#include "Effects/GlowSpriteComponent.h"
#include "Effects/LiquidOrbComponent.h"
#include "Effects/SwarmComponent.h"
#include "Effects/FlockComponent.h"
#include "Effects/GroundMarksComponent.h"
#include "Effects/WaterAreaComponent.h"
#include "Gameplay/MovingSurfaceComponent.h"
#include "Gameplay/ClimbableComponent.h"
#include "Gameplay/ClimberComponent.h"
#include "Gameplay/BreakableComponent.h"
#include "Effects/FoliageComponent.h"
#include "Effects/EffectShapeComponent.h"
#include "Gameplay/CutsceneComponent.h"
#include "Gameplay/FogGateComponent.h"
#include "Gameplay/CharacterActionsComponent.h"
#include "Gameplay/CharacterSoundsComponent.h"
#include "Gameplay/CurrencyComponent.h"
#include "Gameplay/HealingFlaskComponent.h"
#include "Gameplay/LevelUpComponent.h"
#include "Gameplay/EnemyComponent.h"
#include "Gameplay/EnemyHealthBarComponent.h"
#include "Gameplay/HealthComponent.h"
#include "Gameplay/HitboxComponent.h"
#include "Gameplay/PoiseComponent.h"
#include "Gameplay/PostureComponent.h"
#include "Gameplay/WrathComponent.h"
#include "Gameplay/SummonComponent.h"
#include "Gameplay/MountComponent.h"
#include "Gameplay/TetherComponent.h"
#include "Gameplay/WeaponFormsComponent.h"
#include "Gameplay/PreparationComponent.h"
#include "Gameplay/PickupComponent.h"
#include "Gameplay/TerrainComponent.h"
#include "Gameplay/ShieldComponent.h"
#include "Gameplay/StaminaComponent.h"
#include "Gameplay/CharacterAnimationComponent.h"
#include "Gameplay/CharacterControllerComponent.h"
#include "Gameplay/FollowCameraComponent.h"
#include "Gameplay/LockOnComponent.h"
#include "Gameplay/StrikeAimComponent.h"
#include "Gameplay/LockOnTargetComponent.h"
#include "Gameplay/MeleeEnemyComponent.h"
#include "Gameplay/PlayerHUDComponent.h"
#include "Gameplay/RespawnComponent.h"
#include "Gameplay/ProjectileComponent.h"
#include "Gameplay/SpellCasterComponent.h"

namespace Sunta
{

class Mesh;
class Material;

struct TagComponent
{
	std::string name = "New Entity";

	static void RegisterToInspector()
	{
		InspectorComponentRegistry::RegisterComponent<TagComponent>("Tag", EngineAssets::Icons::Transform,
			{
				ADD_PROPERTY(TagComponent, name, PropertyDataType::String)
			});
	}

};

struct TransformComponent
{
	glm::vec3 position = glm::vec3(0.0f);
	glm::vec3 rotation = glm::vec3(0.0f);
	glm::vec3 scale	   = glm::vec3(1.0f);

	glm::quat rotationQuaternion = glm::quat(1.0f, 0.0f, 0.0f, 0.0f);

	bool isDirty = true;

	TransformComponent(const glm::vec3& position)
		: position(position) { }

	TransformComponent() = default;

	// The placement relative to the parent (to the world for an entity without a parent)
	glm::mat4 GetLocalMatrix() const
	{
		return Math::ComposeTransform({ position, rotationQuaternion, scale });
	}

	void SetFromLocalMatrix(const glm::mat4& matrix)
	{
		const TransformParts parts = Math::DecomposeTransform(matrix);

		position           = parts.position;
		rotationQuaternion = parts.rotation;
		scale              = parts.scale;

		SyncEulerFromQuaternion();
		isDirty = true;
	}

	void SyncQuaternionFromEuler()
	{
		rotationQuaternion = glm::quat(glm::radians(rotation));
	}

	// Syncs Euler angles from the quaternion while preventing abrupt 180 degree representation flips
	//
	// Quaternions have multiple equivalent Euler representations. Standard glm::eulerAngles()
	// can flip between them, causing huge visual jumps in inspector values or interpolation
	//
	// We check both candidates, measure their wrapped angle distance to the current rotation,
	// and pick whichever representation is closest
	void SyncEulerFromQuaternion()
	{
		glm::vec3 newRotation = glm::degrees(glm::eulerAngles(rotationQuaternion));

		// Every 3D orientation has exactly TWO unique Euler representations (ignoring 360 degrees wraps)
		// 'newRotation' is the first, and 'flippedAlternative' is the second valid way to write it
		glm::vec3 flippedAlternative = glm::vec3(
			newRotation.x + 180.0f,
			180.0f - newRotation.y,
			newRotation.z + 180.0f
		);

		// glm::mod is floating-point modulo
		// Wrapping angles into [-180, 180] degrees handles all 360 degrees multiples automatically,
		// so we only ever need to compare these two representations
		auto wrapAngles = [](const glm::vec3& angles)
			{
				return glm::mod(angles + 180.0f, 360.0f) - 180.0f;
			};

		float distToNew     = glm::length(wrapAngles(newRotation        - rotation));
		float distToFlipped = glm::length(wrapAngles(flippedAlternative - rotation));

		// Pick whichever representation is closer to the current rotation to maintain continuity
		glm::vec3 closerRotation = (distToFlipped < distToNew) ? flippedAlternative : newRotation;

		rotation = wrapAngles(closerRotation);
	}

	static void RegisterToInspector()
	{
		InspectorComponentRegistry::RegisterComponent<TransformComponent>("Transform", EngineAssets::Icons::Transform,
			{
				ADD_PROPERTY(TransformComponent, position, PropertyDataType::Float3),
				ADD_PROPERTY(TransformComponent, rotation, PropertyDataType::Float3),
				ADD_PROPERTY(TransformComponent, scale,	   PropertyDataType::Float3)
			},
			[](void* data)
			{
				auto* transform = static_cast<TransformComponent*>(data);
				transform->SyncQuaternionFromEuler();
				transform->isDirty = true;
			});
	}
};

struct WorldMatrixComponent
{
	glm::mat4 matrix = glm::mat4(1.0f);
};

// Makes this entity a child of another one: it moves, turns and scales together with its parent
// Its Transform is then relative to the parent (position 0 = where the parent is)
//
// The child can also follow a bone of the parent's Model ('boneName', e.g. 'Weapon_R' of the Knight):
// a sword that is a child of the player, on the bone of the hand, swings with every animation
//
// In the editor: drag an entity onto another one in the Hierarchy to make it its child,
// drag it onto the empty space below the list (or use Unparent) to make it free again
// Children of a moving physics body follow it, but physics never moves a child on its own
struct ParentComponent
{
	unsigned int parentID = 0;

	// Empty: follows the parent itself. Otherwise the name of a bone (or socket) of the parent's Model
	std::string boneName;
	// Follows only where the bone is, turned as the parent (not as the bone): a halo over a monster's head rises
	// and sinks with its jumps and slams, but stays level
	bool followsBonePositionOnly = false;

	static void RegisterToInspector()
	{
		// The Inspector draws it with a drawer (name of the parent, dropdown of its bones), so there is no list of properties
		InspectorComponentRegistry::RegisterComponent<ParentComponent>("Parent", EngineAssets::Icons::Transform, { });
	}
};

struct ScriptContainer
{
	std::string scriptPath;
	std::time_t lastWriteTime = 0;

	bool isStarted = false;
	Entity owner;

	sol::environment environment;

	// protected_function = a Lua error comes back as a result we can log,
	// instead of being silently lost
	sol::protected_function onStartFunc;
	sol::protected_function onUpdateFunc;

	sol::protected_function onTriggerEnterFunc;
	sol::protected_function onTriggerStayFunc;
	sol::protected_function onTriggerExitFunc;

	sol::protected_function onCollisionEnterFunc;
	sol::protected_function onCollisionStayFunc;
	sol::protected_function onCollisionExitFunc;

	sol::protected_function onDamagedFunc;

	// Calls one Lua callback. If the script has an error, we log the script, the function and the Lua message
	// (it contains the line number), then disable that callback until the script is saved (hot-reloaded) again
	// Without disabling it, the same error would be logged every frame
	template<typename... Args>
	void CallFunction(sol::protected_function& function, std::string_view functionName, Args&&... args)
	{
		sol::protected_function_result result = function(std::forward<Args>(args)...);
		if (result.valid())
			return;

		sol::error error = result;
		SUNTA_ENGINE_LOG_ERROR("Lua error in '{0}', function {1}: {2}", scriptPath, functionName, error.what());
		SUNTA_ENGINE_LOG_ERROR("{0} is disabled until you save '{1}' again", functionName, scriptPath);

		function = sol::protected_function();
	}
};

struct ScriptComponent
{
	unsigned int entityID = 0;
	std::vector<ScriptContainer> scripts;

	void AddScript(const std::string& filepath)
	{
		if (filepath.empty())
			return;

		ScriptContainer& container = scripts.emplace_back();
		container.scriptPath = filepath;
	}

	void ReloadScript(ScriptContainer& container, const Entity& entity)
	{
		using namespace Scripting;

		if (container.scriptPath.empty())
			return;

		auto& luaState = ScriptingEngine::GetState();

		// Create separated environment, so that every script we attach (e.g on enemy, player) have their own variables
		sol::environment scriptEnvironment(luaState, sol::create, luaState.globals());

		container.owner = entity;

		// Tell the script which entity it belongs to (available in Lua as 'this')
		scriptEnvironment[Fields::This] = entity; // the entity of this script, with its components (this.name, this.transform, ...)


		// Load Lua text file
		sol::protected_function_result result = luaState.script_file(container.scriptPath, scriptEnvironment);
		if (!result.valid())
		{
			sol::error error = result;
			SUNTA_ENGINE_LOG_ERROR("Error Loading Lua script '{0}': '{1}'", container.scriptPath, error.what());
			return;
		}

		container.environment = scriptEnvironment;

		if (std::filesystem::exists(container.scriptPath))
			container.lastWriteTime = std::filesystem::last_write_time(container.scriptPath).time_since_epoch().count();

		// assign OnStart to container if it exists in Lua
		if (scriptEnvironment[Functions::OnStart].is<sol::function>())
		{
			container.onStartFunc = scriptEnvironment[Functions::OnStart];
			container.CallFunction(container.onStartFunc, Functions::OnStart);
		}

		// assign OnUpdate to container if it exists in Lua
		if (scriptEnvironment[Functions::OnUpdate].is<sol::function>())
		{
			container.onUpdateFunc = scriptEnvironment[Functions::OnUpdate];
		}

		// Trigger Funcs
		if (scriptEnvironment[Functions::OnTriggerEnter].is<sol::function>())
			container.onTriggerEnterFunc = scriptEnvironment[Functions::OnTriggerEnter];

		if (scriptEnvironment[Functions::OnTriggerStay].is<sol::function>())
			container.onTriggerStayFunc = scriptEnvironment[Functions::OnTriggerStay];

		if (scriptEnvironment[Functions::OnTriggerExit].is<sol::function>())
			container.onTriggerExitFunc = scriptEnvironment[Functions::OnTriggerExit];

		// Collision Funcs
		if (scriptEnvironment[Functions::OnCollisionEnter].is<sol::function>())
			container.onCollisionEnterFunc = scriptEnvironment[Functions::OnCollisionEnter];

		if (scriptEnvironment[Functions::OnCollisionStay].is<sol::function>())
			container.onCollisionStayFunc = scriptEnvironment[Functions::OnCollisionStay];

		if (scriptEnvironment[Functions::OnCollisionExit].is<sol::function>())
			container.onCollisionExitFunc = scriptEnvironment[Functions::OnCollisionExit];

		if (scriptEnvironment[Functions::OnDamaged].is<sol::function>())
			container.onDamagedFunc = scriptEnvironment[Functions::OnDamaged];

		WarnAboutUnknownCallbacks(scriptEnvironment, container.scriptPath);
	}

	void InvokeOnTriggerEnter  (const Entity& other)  { InvokeOnAllScripts(&ScriptContainer::onTriggerEnterFunc,   Scripting::Functions::OnTriggerEnter,   other); }
	void InvokeOnTriggerStay   (const Entity& other)  { InvokeOnAllScripts(&ScriptContainer::onTriggerStayFunc,    Scripting::Functions::OnTriggerStay,    other); }
	void InvokeOnTriggerExit   (const Entity& other)  { InvokeOnAllScripts(&ScriptContainer::onTriggerExitFunc,    Scripting::Functions::OnTriggerExit,    other); }

	void InvokeOnCollisionEnter(const Entity& other)  { InvokeOnAllScripts(&ScriptContainer::onCollisionEnterFunc, Scripting::Functions::OnCollisionEnter, other); }
	void InvokeOnCollisionStay (const Entity& other)  { InvokeOnAllScripts(&ScriptContainer::onCollisionStayFunc,  Scripting::Functions::OnCollisionStay,  other); }
	void InvokeOnCollisionExit (const Entity& other)  { InvokeOnAllScripts(&ScriptContainer::onCollisionExitFunc,  Scripting::Functions::OnCollisionExit,  other); }


	// The entity lost health ('kind' is "weapon", "spell" or "other", 'attacker' the one who did it)
	void InvokeOnDamaged(float amount, const std::string& kind, const Entity& attacker)
	{
		InvokeOnAllScripts(&ScriptContainer::onDamagedFunc, Scripting::Functions::OnDamaged, amount, kind, attacker);
	}

	static void RegisterToInspector()
	{
		InspectorComponentRegistry::RegisterComponent<ScriptComponent>("Script", EngineAssets::Icons::LuaFile, { });
	}

private:
	// Calls one Lua callback on every script of this component (if the script defines it)
	//
	// 'callback' is a pointer to a MEMBER of ScriptContainer (e.g. &ScriptContainer::onTriggerEnterFunc)
	// It doesn't point to a function or to a specific object, it only says WHICH field to use
	//
	// 'script.*callback' then means: take that field from this specific 'script' object
	// So with callback = &ScriptContainer::onTriggerEnterFunc, 'script.*callback' is the same as 'script.onTriggerEnterFunc'
	//
	// This lets us write the loop once and reuse it for all 6 callbacks (trigger/collision enter/stay/exit)
	template<typename... Args>
	void InvokeOnAllScripts(sol::protected_function ScriptContainer::* callback, std::string_view functionName, Args&&... args)
	{
		for (auto& script : scripts)
		{
			sol::protected_function& function = script.*callback;
			if (function.valid())
				script.CallFunction(function, functionName, std::forward<Args>(args)...);
		}
	}

	static bool IsKnownCallbackName(std::string_view name)
	{
		using namespace Scripting;

		return name == std::string_view(Functions::OnStart)
			|| name == std::string_view(Functions::OnUpdate)
			|| name == std::string_view(Functions::OnTriggerEnter)
			|| name == std::string_view(Functions::OnTriggerStay)
			|| name == std::string_view(Functions::OnTriggerExit)
			|| name == std::string_view(Functions::OnCollisionEnter)
			|| name == std::string_view(Functions::OnCollisionStay)
			|| name == std::string_view(Functions::OnCollisionExit)
			|| name == std::string_view(Functions::OnDamaged);
	}

	// A misspelled callback (e.g. 'OnUpdte') is valid Lua, so nothing would fail and nothing would happen
	// Every function a script defines that starts with "On" but isn't a known callback gets a warning
	static void WarnAboutUnknownCallbacks(const sol::environment& scriptEnvironment, const std::string& scriptPath)
	{
		scriptEnvironment.for_each([&](const sol::object& key, const sol::object& value)
			{
				if (!key.is<std::string>() || !value.is<sol::function>())
					return;

				std::string name = key.as<std::string>();
				if (name.rfind("On", 0) == 0 && !IsKnownCallbackName(name))
					SUNTA_ENGINE_LOG_WARNING("Script '{0}' defines '{1}', but the engine has no such callback (typo?)", scriptPath, name);
			});
	}
};

struct MeshComponent
{
	static constexpr const char* NULL_ASSET_NAME = "None";

	bool isVisible = true;
	std::string meshName = NULL_ASSET_NAME;
	std::string materialName = NULL_ASSET_NAME;

	std::shared_ptr<Mesh> mesh;
	std::shared_ptr<Material> material;

	bool isDirty = true;

	// Constructor for Init via Primive
	MeshComponent(std::shared_ptr<Mesh> mesh, std::shared_ptr<Material> material)
		: mesh(mesh)
		, material(material)
		, isDirty(false) { }

	// Constructor for Init via asset name
	MeshComponent(std::shared_ptr<Mesh> mesh, std::shared_ptr<Material> material,
		const std::string& meshName, const std::string& materialName)
		: mesh(mesh)
		, material(material)
		, meshName(meshName)
		, materialName(materialName) { }

	MeshComponent() = default;

	static void RegisterToInspector()
	{
		InspectorComponentRegistry::RegisterComponent<MeshComponent>("Mesh", EngineAssets::Icons::Bonfire,
			{
				ADD_PROPERTY(MeshComponent, isVisible, PropertyDataType::Bool),

				ADD_ASSET(MeshComponent, meshName,	   AssetType::Mesh),
				ADD_ASSET(MeshComponent, materialName, AssetType::Material)
			},
			[](void* data)
			{
				auto* component = static_cast<MeshComponent*>(data);
				component->isDirty = true;
			});

	}

};

struct ModelComponent
{
	static constexpr const char* NULL_ASSET_NAME = "None";

	static constexpr float MaxEmissiveStrength = 10.0f;

	bool isDirty = true;
	bool isVisible = true;

	std::string modelName = NULL_ASSET_NAME;
	std::shared_ptr<ModelData> modelData;

	// How strongly the model's own light shines (its *_emissive texture: glowing cracks, embers), 0 = off.
	// A script or the Boss can change it during the game, e.g. this.model.emissiveStrength = 2
	float emissiveStrength = 1.0f;

	// How much of the scene's fog lies over the model (1 = as over everything, 0.3 = it shows through a thick haze):
	// scenery far away on the horizon - a giant, a mountain, a tower - stays a silhouette instead of fading out
	float fogAmount = 1.0f;

	// More than 0: a moving thing that may swing in front of the follow camera (a censer on a chain, a pendulum blade) is
	// seen through while it is within this many meters of the line from the lens to the player
	float fadeBeforeCameraRadius = 0.0f;

	// Set by a script, not saved with the scene: 'darkness' takes the model's colors away (1 = a black silhouette),
	// 'glowColor' is light it gives off all over (an aura; white and strong = a figure of pure light).
	// this.model.darkness = 1, this.model.glow = vec3(1.2, 0.6, 0.1)
	float     darkness  = 0.0f;
	glm::vec3 glowColor = glm::vec3(0.0f);
	// How much of the model is left out in a fine screen-door pattern (0 = solid, 1 = gone): a body between the camera
	// and the player is seen through (FollowCameraSystem), not saved with the scene
	float     screenDoor = 0.0f;
	// 'rimGlow' is light along its outline only (the edges that turn away from the camera): a figure outlined in light
	// without turning flat. this.model.rimGlow = vec3(1.0, 0.7, 0.2)
	glm::vec3 rimGlow   = glm::vec3(0.0f);
	// 'fillLight' is light from the camera's side on the model's own colors (strongest on what faces the camera): a
	// figure with the sun behind it keeps its tones instead of turning into a black blob. this.model.fillLight = vec3(0.2)
	glm::vec3 fillLight = glm::vec3(0.0f);
	// Blood (or mud, ash) on the body: its color and how much of the body it covers (0..1), in patches that stay where
	// they are on the body as it moves. Filled by the combat (Health's 'stainPerHurt' and the rest), not saved.
	// this.model.stain = vec4(0.2, 0.02, 0.03, 0.5)
	glm::vec4 stain     = glm::vec4(0.0f);
	// 'aura' is a soft light around the figure, out beyond its outline (a second, slightly bigger copy of it drawn as
	// light, brightest at its edges): a figure wrapped in a golden glow. this.model.aura = vec3(1.4, 0.8, 0.2),
	// this.model.auraSize = 0.12 (meters out from the body)
	glm::vec3 aura      = glm::vec3(0.0f);
	float     auraSize  = 0.1f;
	// 0..1: how far the model's expression shape is put on (its first morph target, e.g. a smile modelled on the face)
	float     expression = 0.0f;

	// Cloth of a model without bones waving in the scene's wind (a banner, a hanging rag; VISUAL_ALIVE_STUDY #3):
	// everything hanging below 'swayTop' (meters up the model as made) bends with the wind, more the lower it hangs, by
	// 'windSway' meters for every m/s of it at the bottom of its 'swayLength'; nothing above or below that stretch moves
	float     windSway   = 0.0f;
	float     swayTop    = 2.0f;
	float     swayLength = 2.0f;

	ModelComponent(const std::string& modelName)
		: modelName(modelName) { }

	ModelComponent() = default;

	static void RegisterToInspector()
	{
		InspectorComponentRegistry::RegisterComponent<ModelComponent>("Model", EngineAssets::Icons::Skeleton,
			{
				ADD_PROPERTY(ModelComponent, isVisible, PropertyDataType::Bool),
				ADD_ASSET(ModelComponent, modelName, AssetType::Model),
				ADD_PROPERTY_RANGED(ModelComponent, emissiveStrength, PropertyDataType::Float, 0.0f, MaxEmissiveStrength),
				ADD_PROPERTY_RANGED(ModelComponent, fogAmount, PropertyDataType::Float, 0.0f, 1.0f),
				ADD_PROPERTY_RANGED(ModelComponent, fadeBeforeCameraRadius, PropertyDataType::Float, 0.0f, 5.0f),
				ADD_PROPERTY_RANGED(ModelComponent, windSway, PropertyDataType::Float, 0.0f, 0.5f),
				ADD_PROPERTY_RANGED(ModelComponent, swayTop, PropertyDataType::Float, 0.0f, 20.0f),
				ADD_PROPERTY_RANGED(ModelComponent, swayLength, PropertyDataType::Float, 0.1f, 20.0f)
			},
			[](void* data)
			{
				static_cast<ModelComponent*>(data)->isDirty = true;
			});
	}
};

struct AnimatorComponent
{
	Animator animator;
	std::string currentAnimationName;
	bool needsModelSync = true;

	// Bones that swing on their own: a cape, a loincloth (see SpringBoneSettings; an empty prefix: none)
	SpringBoneSettings springBones;
	bool               areSpringsSet = false;

	static void RegisterToInspector()
	{
		InspectorComponentRegistry::RegisterComponent<AnimatorComponent>("Animator", EngineAssets::Icons::AnimationController, { });
	}
};

struct BoxColliderComponent
{
	bool showGizmos = false;

	glm::vec3 localOffset = glm::vec3(0.0f);
	glm::vec3 halfExtents = glm::vec3(0.5f);

	bool isTrigger = false;

	// Off: the follow camera goes through it (an unseen wall at the edge of an arena: it keeps the fighters in, but
	// the camera pushed by it would come up to the player's head)
	bool blocksCamera = true;

	// Which layers this one collides with is decided by the project's collision rules (editor: Project > Collision Layers & Matrix...)
	CollisionLayer layer = DefaultCollisionLayer;

	OBB worldOBB;

	static void RegisterToInspector()
	{
		InspectorComponentRegistry::RegisterComponent<BoxColliderComponent>("Box Collider", EngineAssets::Icons::BoxCollider,
			{
				ADD_PROPERTY(BoxColliderComponent, showGizmos,	 PropertyDataType::Bool),
				ADD_PROPERTY(BoxColliderComponent, localOffset,	 PropertyDataType::Float3),
				ADD_PROPERTY(BoxColliderComponent, halfExtents,	 PropertyDataType::Float3),
				ADD_PROPERTY(BoxColliderComponent, isTrigger,	 PropertyDataType::Bool),
				ADD_PROPERTY(BoxColliderComponent, blocksCamera, PropertyDataType::Bool),
				ADD_PROPERTY(BoxColliderComponent, layer,		 PropertyDataType::CollisionLayer)
			});
	}
};

struct PhysicsBodyComponent
{
	// Kinematic body ISN'T MOVED BY GRAVITY NOR COLLISIONS
	// Kinmeatic body controls its own movement (e.g Player controlled by keyboard input)
	// Kinematic body STILL WORKS WITH COLLISIONS, it's just nothing "pushes it" automatically 
	// Kinematic body gets its velocity from the distance it travelled with MovePosition,
	// so it can push other bodies it hits (setting transform.position directly is a teleport and gives no velocity)

	bool isKinematic = false;
	bool useGravity  = true;

	glm::vec3 velocity        = glm::vec3(0.0f);

	// Angular Velocity         = how the object spins
	// Direction of this vector = the axis it spins around
	// Length of this vector    = spin speed in radians / second
	// E.g. (0, 3.14, 0)		= spinning around the up-axis at half a turn per secound
	glm::vec3 angularVelocity = glm::vec3(0.0f);

	// Freeze Rotation = the body can't spin around the chosen axis (e.g. a player that must not fall over)
	// For an upright player freeze X and Z, and leave Y free so it can still turn left and right
	// The axes are the body's OWN (local) axes, the same as in Unity
	bool freezeRotationX = false;
	bool freezeRotationY = false;
	bool freezeRotationZ = false;

	// restitution = how bouncy object is when it hits something
	float mass = 1.0f;
	float restitution = 0.2f; // 0 = no bounce (sandbag), 1 = SUPER BOUNCY (rubber ball)

	// How much the surface resists sliding: 0 = ice (frictionless), 1 = rubber (strong grip)
	// When two bodies touch, their frictions combine as sqrt(frictionA * frictionB)
	float friction = 0.5f;

	// How quickly motion fades away on its own (like air resistance etc.)
	// 0 = nothing slows down, higher = stops sooner
	float linearDamping = 0.05f;
	float angularDamping = 0.05f;

	// Skips all physics updates when true, stopping tiny leftover values 
	// from causing endless jittering and Inspector flickering
	// Without this, a box resting on the floor would keep getting moved by
	// tiny leftover numbers forever
	bool  isSleeping		   = false;
	float timeSpentAlmostStill = 0.0f;

	// Only for kinematic bodies: where a script asked the body to move to (see PhysicsSystem::MovePosition)
	// Physics moves the body there during the next update and works out its velocity from the distance
	// travelled, so the body can push other bodies on the way
	glm::vec3 kinematicTarget = glm::vec3(0.0f);
	bool hasKinematicTarget = false;

	static void RegisterToInspector()
	{
		InspectorComponentRegistry::RegisterComponent<PhysicsBodyComponent>("Physics Body", EngineAssets::Icons::Physics,
			{
				ADD_PROPERTY(PhysicsBodyComponent, isKinematic,	     PropertyDataType::Bool),
				ADD_PROPERTY(PhysicsBodyComponent, useGravity,	     PropertyDataType::Bool),
				ADD_PROPERTY(PhysicsBodyComponent, velocity,	     PropertyDataType::Float3),
				ADD_PROPERTY(PhysicsBodyComponent, angularVelocity,	 PropertyDataType::Float3),
				ADD_PROPERTY(PhysicsBodyComponent, mass,		     PropertyDataType::Float),
				ADD_PROPERTY(PhysicsBodyComponent, restitution,		 PropertyDataType::Float),
				ADD_PROPERTY(PhysicsBodyComponent, friction,		 PropertyDataType::Float),
				ADD_PROPERTY(PhysicsBodyComponent, freezeRotationX,	 PropertyDataType::Bool),
				ADD_PROPERTY(PhysicsBodyComponent, freezeRotationY,	 PropertyDataType::Bool),
				ADD_PROPERTY(PhysicsBodyComponent, freezeRotationZ,	 PropertyDataType::Bool),
			});
	}
};

// The light of the sun or the moon: parallel rays from one direction (the entity's rotation)
// The first one with 'castsShadows' casts shadows (see ShadowRenderer): 'shadowDistance' meters around the camera,
// 'shadowStrength' how dark they are (1 = only the ambient light is left), 'shadowSoftness' how soft their edge is
// (0 = hard, 1..3 = more samples), 'shadowResolution' the pixels of the shadow map (sharper for more memory and time)
struct DirectionalLightComponent
{
	// Limits of the sliders in the Inspector
	static constexpr float MinShadowDistance = 5.0f;
	static constexpr float MaxShadowDistance = 200.0f;

	LightColor color;

	bool  castsShadows     = true;
	float shadowDistance   = 30.0f;
	float shadowStrength   = 0.85f;
	int   shadowSoftness   = 1;
	int   shadowResolution = 2048;

	static void RegisterToInspector()
	{
		InspectorComponentRegistry::RegisterComponent<DirectionalLightComponent>("Directional Light", EngineAssets::Icons::DirectionalLight,
			{
				ADD_PROPERTY(DirectionalLightComponent, color.ambientIntensity,	 PropertyDataType::Color),
				ADD_PROPERTY(DirectionalLightComponent, color.diffuseIntensity,	 PropertyDataType::Color),
				ADD_PROPERTY(DirectionalLightComponent, color.specularIntensity, PropertyDataType::Color),
				ADD_PROPERTY(DirectionalLightComponent, castsShadows,            PropertyDataType::Bool),
				ADD_PROPERTY_RANGED(DirectionalLightComponent, shadowDistance,   PropertyDataType::Float, MinShadowDistance, MaxShadowDistance),
				ADD_PROPERTY_RANGED(DirectionalLightComponent, shadowStrength,   PropertyDataType::Float, 0.0f, 1.0f),
				ADD_PROPERTY(DirectionalLightComponent, shadowSoftness,          PropertyDataType::Int),
				ADD_PROPERTY(DirectionalLightComponent, shadowResolution,        PropertyDataType::Int)
			});
	}
};

struct PointLightComponent
{
	LightColor  color;
	Attenuation attenuation;
	// A flame's light: 0 = steady, 1 = a torch in the wind - its brightness breathes and stutters (two noises, each
	// light at its own pace) and it sways a few centimeters, so the shadows and lit walls around it never stand still
	float       flicker = 0.0f;

	static void RegisterToInspector()
	{
		InspectorComponentRegistry::RegisterComponent<PointLightComponent>("Point Light", EngineAssets::Icons::PointLight,
			{
				ADD_PROPERTY(PointLightComponent, color.ambientIntensity,	PropertyDataType::Color),
				ADD_PROPERTY(PointLightComponent, color.diffuseIntensity,	PropertyDataType::Color),
				ADD_PROPERTY(PointLightComponent, color.specularIntensity,	PropertyDataType::Color),

				ADD_PROPERTY(PointLightComponent, attenuation.constant,		PropertyDataType::Float),
				ADD_PROPERTY(PointLightComponent, attenuation.linear,		PropertyDataType::Float),
				ADD_PROPERTY(PointLightComponent, attenuation.quadratic,	PropertyDataType::Float),
				ADD_PROPERTY_RANGED(PointLightComponent, flicker,			PropertyDataType::Float, 0.0f, 1.0f)
			});
	}
};

struct SpotLightComponent
{
	LightColor  color;
	Attenuation attenuation;

	float innerCutOffAngle  = 12.5f;
	float outerCutOffAngle	= 17.5f;

	static void RegisterToInspector()
	{
		InspectorComponentRegistry::RegisterComponent<SpotLightComponent>("Spotlight", EngineAssets::Icons::Spotlight,
			{
				ADD_PROPERTY(SpotLightComponent, color.ambientIntensity,	PropertyDataType::Color),
				ADD_PROPERTY(SpotLightComponent, color.diffuseIntensity,	PropertyDataType::Color),
				ADD_PROPERTY(SpotLightComponent, color.specularIntensity,	PropertyDataType::Color),

				ADD_PROPERTY(SpotLightComponent, attenuation.constant,		PropertyDataType::Float),
				ADD_PROPERTY(SpotLightComponent, attenuation.linear,		PropertyDataType::Float),
				ADD_PROPERTY(SpotLightComponent, attenuation.quadratic,		PropertyDataType::Float),

				ADD_PROPERTY(SpotLightComponent, innerCutOffAngle,			PropertyDataType::Float),
				ADD_PROPERTY(SpotLightComponent, outerCutOffAngle,			PropertyDataType::Float)
			});
	}
};

// The point of view the game is drawn from
// The Transform of the entity decides where the camera stands and where it looks:
// the camera looks along the -Z axis of the entity, +Y is up
// While the game plays, the first active camera replaces the free camera of the editor
struct CameraComponent
{
	static constexpr float MinFieldOfView = 1.0f;
	static constexpr float MaxFieldOfView = 179.0f;
	static constexpr float MinNearPlane   = 0.01f;

	float fieldOfView = 45.0f; // vertical, in degrees
	float nearPlane   = 0.1f;
	float farPlane    = 100.0f;
	bool  isActive    = true;

	static void RegisterToInspector()
	{
		InspectorComponentRegistry::RegisterComponent<CameraComponent>("Camera", EngineAssets::Icons::Transform,
			{
				ADD_PROPERTY_RANGED(CameraComponent, fieldOfView, PropertyDataType::Float, MinFieldOfView, MaxFieldOfView),
				ADD_PROPERTY(CameraComponent, nearPlane, PropertyDataType::Float),
				ADD_PROPERTY(CameraComponent, farPlane,  PropertyDataType::Float),
				ADD_PROPERTY(CameraComponent, isActive,  PropertyDataType::Bool)
			});
	}
};


}