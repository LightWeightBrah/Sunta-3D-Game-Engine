#include "Core/SuntaPreCompiled.h"

#include <glad/glad.h>

#include <glm/glm.hpp>

#include "Renderer/VertexBuffer.h"
#include "Renderer/ElementBuffer.h"

#include "Scene.h"
#include "WorldSpawner.h"
#include "Core/EngineTime.h"
#include "Core/InputManager.h"
#include "Gameplay/InputBindings.h"
#include "Core/InputPlayback.h"
#include "Scene/Camera.h"
#include "Core/ResourceManager.h"
#include "Renderer/Primitives.h"
#include "Renderer/Shader.h"
#include "Renderer/Renderer.h"
#include "Renderer/Material.h"
#include "Core/Log.h"
#include "Events/EventBus.h"
#include "Core/KeyCodes.h"
#include "Core/EngineAssets.h"
#include "ECS/Component.h"
#include "ECS/Systems.h"
#include "Renderer/RendererDevice.h"
#include "Renderer/Mesh.h"
#include "Utilities/MathUtilities.h"
#include "EntityFactory.h"
#include "Renderer/DebugRenderer.h"
#include "Physics/CollisionSystem.h"
#include "Physics/CollisionShapes.h"
#include "Physics/PhysicsSystem.h"
#include "Gameplay/BonfireSystem.h"
#include "Gameplay/MountSystem.h"
#include "Gameplay/MovingSurfaceSystem.h"
#include "Gameplay/ClimbSystem.h"
#include "Gameplay/TetherSystem.h"
#include "Gameplay/WeaponFormsSystem.h"
#include "Gameplay/PreparationSystem.h"
#include "Gameplay/PickupSystem.h"
#include "Gameplay/TerrainSystem.h"
#include "Gameplay/CharacterActionsSystem.h"
#include "Gameplay/CombatSystem.h"
#include "Gameplay/TestBot.h"
#include "Gameplay/StrikeAimSystem.h"
#include "Gameplay/EnemySystem.h"
#include "Renderer/UIRenderer.h"
#include "Gameplay/PauseMenu.h"
#include "Gameplay/InventoryScreen.h"
#include "Gameplay/Narration.h"
#include "Gameplay/HUDSystem.h"
#include "Gameplay/RespawnSystem.h"
#include "Gameplay/BossSystem.h"
#include "Effects/ParticleSystem.h"
#include "Effects/LiquidOrbRenderer.h"
#include "Effects/SwarmSystem.h"
#include "Effects/FoliageSystem.h"
#include "Effects/Wind.h"
#include "Effects/FlockSystem.h"
#include "Effects/GroundMarksSystem.h"
#include "Gameplay/BreakableSystem.h"
#include "Effects/EffectSystem.h"
#include "Gameplay/DeveloperCheats.h"
#include "Effects/WeaponTrailSystem.h"
#include "Gameplay/SpellSystem.h"
#include "Gameplay/TimeScaleSystem.h"
#include "Audio/AudioSystem.h"
#include "Gameplay/CharacterSoundsSystem.h"
#include "Gameplay/CurrencySystem.h"
#include "Gameplay/HealingFlaskSystem.h"
#include "Gameplay/WrathSystem.h"
#include "Gameplay/SummonSystem.h"
#include "Gameplay/LevelUpSystem.h"
#include "Gameplay/CutsceneSystem.h"
#include "Renderer/PostProcessing.h"
#include "Renderer/ShadowRenderer.h"
#include "Renderer/SkyboxRenderer.h"
#include "Gameplay/StaminaSystem.h"
#include "Gameplay/CharacterAnimationSystem.h"
#include "Gameplay/CharacterControllerSystem.h"
#include "Gameplay/FollowCameraSystem.h"
#include "Gameplay/LockOnSystem.h"

namespace Sunta
{

namespace
{
	// The camera of an entity looks along the -Z axis of the entity, with +Y up
	const glm::vec3 CameraLocalForward = glm::vec3(0.0f, 0.0f, -1.0f);
	const glm::vec3 CameraLocalUp      = glm::vec3(0.0f, 1.0f,  0.0f);

	// The frustum drawn for a camera in the editor is short, the real far plane would be far outside the screen
	constexpr float CameraGizmoDepth            = 2.0f;
	constexpr float CameraGizmoMaxFieldOfView   = 120.0f;
	constexpr unsigned int CameraGizmoRingCorners = 4;
	const glm::vec3 CameraGizmoColor = glm::vec3(1.0f, 0.85f, 0.2f);

	// The box of a weapon (View > Show Weapon Hitboxes): green, red for a moment after it hurt someone
	const glm::vec3 HitboxColor         = glm::vec3(0.2f, 1.0f, 0.2f);
	const glm::vec3 HitboxJustHitColor  = glm::vec3(1.0f, 0.1f, 0.1f);

	// The line of sight of the lock-on (View > Show Lock-On Sight Rays)
	const glm::vec3 SightRayClearColor      = glm::vec3(0.2f, 1.0f, 0.2f);
	const glm::vec3 SightRayBlockedColor    = glm::vec3(1.0f, 0.15f, 0.15f);
	const glm::vec3 SightRayHiddenPartColor = glm::vec3(0.5f, 0.5f, 0.5f);
	const glm::vec3 SightRayHitColor        = glm::vec3(1.0f, 0.6f, 0.0f);
	constexpr float SightRayHitMarkHalfSize = 0.25f;

	// The paths of the cutscene cameras (View > Show Cutscene Camera Paths)
	const glm::vec3 CutscenePointColor     = glm::vec3(1.0f, 0.85f, 0.2f);
	const glm::vec3 CutscenePathColor      = glm::vec3(0.3f, 0.8f, 1.0f);
	const glm::vec3 CutsceneLookColor      = glm::vec3(0.6f, 0.6f, 0.6f);
	constexpr float CutscenePointHalfSize  = 0.15f;

	// A camera has no mesh, so the mouse picks it by a small box in front of it
	const glm::vec3 CameraPickingBoxMin = glm::vec3(-0.3f, -0.2f, -0.8f);
	const glm::vec3 CameraPickingBoxMax = glm::vec3( 0.3f,  0.2f,  0.0f);

	void DrawSightRay(const LockOnSystem::SightRay& sightRay, const SceneData& sceneData)
	{
		if (!sightRay.isBlocked)
		{
			DebugRenderer::DrawLine(sightRay.from, sightRay.to, SightRayClearColor, sceneData);
			return;
		}

		DebugRenderer::DrawLine(sightRay.from, sightRay.hitPoint, SightRayBlockedColor, sceneData);
		DebugRenderer::DrawLine(sightRay.hitPoint, sightRay.to, SightRayHiddenPartColor, sceneData);
		DebugRenderer::DrawCross(sightRay.hitPoint, SightRayHitMarkHalfSize, SightRayHitColor, sceneData);
	}

	float GetClampedFieldOfView(const CameraComponent& camera)
	{
		return glm::clamp(camera.fieldOfView, CameraComponent::MinFieldOfView, CameraComponent::MaxFieldOfView);
	}

	glm::mat4 MakeCameraViewMatrix(const TransformComponent& transform)
	{
		const glm::quat rotation = glm::normalize(transform.rotationQuaternion);

		const glm::vec3 forward = rotation * CameraLocalForward;
		const glm::vec3 up      = rotation * CameraLocalUp;

		return glm::lookAt(transform.position, transform.position + forward, up);
	}

	glm::mat4 MakeCameraProjectionMatrix(const CameraComponent& camera, float aspectRatio)
	{
		const float nearPlane = glm::max(camera.nearPlane, CameraComponent::MinNearPlane);
		const float farPlane  = glm::max(camera.farPlane, nearPlane + CameraComponent::MinNearPlane);

		return glm::perspective(glm::radians(GetClampedFieldOfView(camera)), aspectRatio, nearPlane, farPlane);
	}

	// The direction a view looks in. In a view matrix the third row points BACKWARDS, so forward is its opposite
	glm::vec3 GetViewForward(const glm::mat4& viewMatrix)
	{
		return -glm::vec3(viewMatrix[0][2], viewMatrix[1][2], viewMatrix[2][2]);
	}

	// Corners of the frustum in the order the box wireframe expects them:
	// the near rectangle (4 corners going around), then the far rectangle (the same order)
	std::array<glm::vec3, BOX_CORNER_COUNT> MakeCameraFrustumCorners(const TransformComponent& transform, const CameraComponent& camera, float aspectRatio)
	{
		const glm::quat rotation = glm::normalize(transform.rotationQuaternion);

		const float fieldOfView = glm::min(GetClampedFieldOfView(camera), CameraGizmoMaxFieldOfView);
		const float tangent     = std::tan(glm::radians(fieldOfView) * 0.5f);

		const float nearDepth = glm::min(glm::max(camera.nearPlane, CameraComponent::MinNearPlane), CameraGizmoDepth);
		const float ringDepths[2] = { nearDepth, CameraGizmoDepth };

		std::array<glm::vec3, BOX_CORNER_COUNT> corners{};

		for (unsigned int ring = 0; ring < 2; ring++)
		{
			const float depth      = ringDepths[ring];
			const float halfHeight = depth * tangent;
			const float halfWidth  = halfHeight * aspectRatio;

			const glm::vec3 ringCorners[CameraGizmoRingCorners] =
			{
				{ -halfWidth, -halfHeight, -depth },
				{ +halfWidth, -halfHeight, -depth },
				{ +halfWidth, +halfHeight, -depth },
				{ -halfWidth, +halfHeight, -depth }
			};

			for (unsigned int corner = 0; corner < CameraGizmoRingCorners; corner++)
				corners[ring * CameraGizmoRingCorners + corner] = transform.position + rotation * ringCorners[corner];
		}

		return corners;
	}
}

// The editor's free camera starts above and behind the middle of the world, looking down at it: a new project's
// floor and cube are in the middle of the view at once
Scene::Scene() 
	: camera(glm::vec3(1.2f, 5.6f, 11.35f), -24.0f, -95.0f)
{
	
}
	
Scene::~Scene()
{
	EventBus::Unsubscribe(resizeEventID);
	EventBus::Unsubscribe(engineModeEventID);

	EventBus::Unsubscribe(triggerEnterEventID);
	EventBus::Unsubscribe(triggerStayEventID);
	EventBus::Unsubscribe(triggerExitEventID);

	EventBus::Unsubscribe(collisionEnterEventID);
	EventBus::Unsubscribe(collisionStayEventID);
	EventBus::Unsubscribe(collisionExitEventID);
}
	
void Scene::Init(RendererDevice& rendererDevice, float windowWidth, float windowHeight)
{
	OnWindowResize(windowWidth, windowHeight);

	resizeEventID = EventBus::Subscribe<WindowResizeEvent>(
		[this](auto& event) { OnWindowResize(static_cast<float>(event.width), static_cast<float>(event.height)); }
	);

	engineModeEventID = EventBus::Subscribe<EngineModeChangedEvent>(
		[this](const EngineModeChangedEvent& event) { OnEngineModeChanged(event); }
	);

	// Trigger Events

	triggerEnterEventID = EventBus::Subscribe<TriggerEnterEvent>(
		[this](const TriggerEnterEvent& event) { OnTriggerEnter(event); }
	);
	triggerStayEventID = EventBus::Subscribe<TriggerStayEvent>(
		[this](const TriggerStayEvent& event) { OnTriggerStay(event); }
	);
	triggerExitEventID = EventBus::Subscribe<TriggerExitEvent>(
		[this](const TriggerExitEvent& event) { OnTriggerExit(event); }
	);

	// Collision Events

	collisionEnterEventID = EventBus::Subscribe<CollisionEnterEvent>(
		[this](const CollisionEnterEvent& event) { OnCollisionEnter(event); }
	);
	collisionStayEventID = EventBus::Subscribe<CollisionStayEvent>(
		[this](const CollisionStayEvent& event) { OnCollisionStay(event); }
	);
	collisionExitEventID = EventBus::Subscribe<CollisionExitEvent>(
		[this](const CollisionExitEvent& event) { OnCollisionExit(event); }
	);

	UpdateActiveCameraData();
}
	
void Scene::OnWindowResize(float windowWidth, float windowHeight)
{
	camera.SetViewportSize(windowWidth, windowHeight);

	// A minimized window has no size, the last proper aspect ratio stays
	if (windowWidth > 0.0f && windowHeight > 0.0f)
	{
		aspectRatio = windowWidth / windowHeight;
		screenSize  = glm::vec2(windowWidth, windowHeight);
	}
}
	
void Scene::OnEngineModeChanged(const EngineModeChangedEvent& event)
{
	isMouseOwnedByGame = (event.mode == EngineMode::Game);
}

glm::vec2 Scene::GetGameLookDelta() const
{
	return isMouseOwnedByGame ? InputManager::GetMouseDelta() : glm::vec2(0.0f);
}

// Trigger Events

void Scene::OnTriggerEnter(const TriggerEnterEvent& event)
{
	Systems::DispatchTriggerEnter(entityManager, event.triggerEntityID, event.otherEntityID);
}

void Scene::OnTriggerStay(const TriggerStayEvent& event)
{
	Systems::DispatchTriggerStay(entityManager, event.triggerEntityID, event.otherEntityID);
}

void Scene::OnTriggerExit(const TriggerExitEvent& event)
{
	Systems::DispatchTriggerExit(entityManager, event.triggerEntityID, event.otherEntityID);
}

// Collision Events

void Scene::OnCollisionEnter(const CollisionEnterEvent& event)
{
	Systems::DispatchCollisionEnter(entityManager, event.collisionEntityID, event.otherEntityID);
}

void Scene::OnCollisionStay(const CollisionStayEvent& event)
{
	Systems::DispatchCollisionStay(entityManager, event.collisionEntityID, event.otherEntityID);
}

void Scene::OnCollisionExit(const CollisionExitEvent& event)
{
	Systems::DispatchCollisionExit(entityManager, event.collisionEntityID, event.otherEntityID);
}

void Scene::ProcessInput()
{
	// A recording of the editor (an input script's "view") starts from a chosen view
	glm::vec3 viewPosition;
	float	  viewPitch = 0.0f, viewYaw = 0.0f;
	if (InputPlayback::TakeEditorView(viewPosition, viewPitch, viewYaw))
		camera.SetPose(viewPosition, viewPitch, viewYaw);

	// The camera of the game is moved by the game (scripts),
	// so the free camera must not fly away on the keys at the same time
	if (ShouldUseSceneCamera())
		return;

	float deltaTime				= EngineTime::deltaTime;
	glm::vec2 mouseDelta		= InputManager::GetMouseDelta();
	
	camera.HandleMouseMovement(mouseDelta.x, mouseDelta.y);
	float scroll = InputManager::GetScrollOffset();
	if (scroll != 0.0f)
		camera.HandleScrolling(scroll);
	
	camera.HandleStayOnHeight(InputManager::IsKeyPressed(SUNTA_KEY_LEFT_ALT));
	
	if (InputManager::IsKeyPressed(SUNTA_KEY_W))
		camera.HandleKeyboardMove(MOVEMENT::FORWARD	, deltaTime);
	if (InputManager::IsKeyPressed(SUNTA_KEY_S))
		camera.HandleKeyboardMove(MOVEMENT::BACKWARD, deltaTime);
	if (InputManager::IsKeyPressed(SUNTA_KEY_A))
		camera.HandleKeyboardMove(MOVEMENT::LEFT	, deltaTime);
	if (InputManager::IsKeyPressed(SUNTA_KEY_D))
		camera.HandleKeyboardMove(MOVEMENT::RIGHT	, deltaTime);
	
	if (InputManager::IsKeyPressed(SUNTA_KEY_SPACE))
		camera.HandleKeyboardMove(MOVEMENT::UP		, deltaTime);
	if (InputManager::IsKeyPressed(SUNTA_KEY_LEFT_SHIFT))
		camera.HandleKeyboardMove(MOVEMENT::DOWN	, deltaTime);
	
}
	
void Scene::Update()
{
	const bool isPlaying = IsPlaying();

	// Escape pauses the game: while its menu is open nothing in the world moves
	if (isPlaying)
	{
		PauseMenu::Update(BonfireSystem::IsPlayerResting(entityManager) || InventoryScreen::IsOpen());
		if (PauseMenu::IsPaused())
		{
			UpdateActiveCameraData();
			return;
		}

		// A book read aloud goes on under the inventory; the inventory stops the world's time as the pause does
		Narration::Update(EngineTime::deltaTime);
		InventoryScreen::Update(entityManager);
		if (InventoryScreen::IsOpen())
		{
			UpdateActiveCameraData();
			return;
		}
	}

	const glm::vec3 cameraForward = TestBot::GetControlForward(GetViewForward(activeCameraData.viewMatrix));
	const glm::vec2 lookDelta     = isPlaying ? GetGameLookDelta() : glm::vec2(0.0f);

	// While a cutscene plays nobody fights: the enemies don't think (the player's keys are off, see CutsceneSystem)
	const bool isCutscene = isPlaying && CutsceneSystem::IsPlaying(entityManager);

	// The game's time: slower during a hit stop or slow motion. The camera, the HUD and the cutscenes keep the real time
	const float gameDeltaTime = isPlaying ? TimeScaleSystem::Update(EngineTime::deltaTime) : EngineTime::deltaTime;

	if (isPlaying)
	{
		Systems::UpdateScripts(entityManager, gameDeltaTime, isScriptHotReloadEnabled);
		TestBot::Update(entityManager, gameDeltaTime);
		LockOnSystem::SetRecordingSightRays(DebugRenderer::GetShowLockOnSightRays());
		LockOnSystem::Update(entityManager, gameDeltaTime, cameraForward, lookDelta);
		if (!isCutscene)
			EnemySystem::Update(entityManager, gameDeltaTime);
		MountSystem::Update(entityManager, gameDeltaTime, cameraForward, isMouseOwnedByGame);
		ClimbSystem::Update(entityManager, gameDeltaTime, isMouseOwnedByGame);
		CharacterControllerSystem::Update(entityManager, gameDeltaTime, cameraForward);
		WeaponFormsSystem::Update(entityManager, gameDeltaTime);
		CharacterActionsSystem::Update(entityManager, isMouseOwnedByGame, gameDeltaTime);
		HealingFlaskSystem::Update(entityManager);
		WrathSystem::Update(entityManager, gameDeltaTime);
		SummonSystem::Update(entityManager, gameDeltaTime);
		StaminaSystem::Update(entityManager, gameDeltaTime);
		TetherSystem::Update(entityManager, gameDeltaTime);
		PhysicsSystem::UpdatePhysics(entityManager, gameDeltaTime);
		// The ground of open worlds holds up whatever the physics let sink into it
		TerrainSystem::KeepBodiesOnGround(entityManager);
		// After the physics moved the mounts: their riders sit in the saddles
		MountSystem::PlaceRiders(entityManager, gameDeltaTime);
	}

	Systems::SyncMeshComponents(entityManager);
	Systems::SyncModelComponents(entityManager);

	if (isPlaying)
	{
		// After physics (needs the speed of the character), before the animators play the chosen animation
		CharacterAnimationSystem::Update(entityManager, gameDeltaTime);
		StrikeAimSystem::Update(entityManager, gameDeltaTime);
		Systems::UpdateAnimators(entityManager, gameDeltaTime);
	}

	// After the animators: a child on a bone (a sword in the hand) follows the pose of this frame
	Systems::UpdateTransform(entityManager);

	// After the transforms: who stands on a moving surface (a box on a bone of a walking giant) goes where it went
	if (isPlaying)
	{
		MovingSurfaceSystem::Carry(entityManager, gameDeltaTime);
		// (then the climbers on their holds, which may be on those surfaces or on bones)
		ClimbSystem::PlaceClimbers(entityManager);
	}

	// After the transforms: the sword hurts where the hand holds it in this frame
	if (isPlaying)
	{
		// The one wind of the scene, for the capes and the particles
		{
			static float windSeconds = 0.0f;
			windSeconds += gameDeltaTime;
			auto& airs = entityManager.GetAllComponents<EnvironmentComponent>();
			if (airs.empty())
				Wind::Set(0.0f, 0.0f, 0.0f, windSeconds);
			else
				Wind::Set(airs.front().windAngle, airs.front().windStrength, airs.front().windGusts, windSeconds);
		}
		CombatSystem::Update(entityManager, gameDeltaTime);
		SpellSystem::Update(entityManager, gameDeltaTime);
		CharacterSoundsSystem::Update(entityManager, gameDeltaTime);
		BossSystem::Update(entityManager, gameDeltaTime);
		// After the bosses woke: the bonus of a fight the player prepared for
		PreparationSystem::Update(entityManager);
		// Before the particles: the copies that land ask for their bursts
		SwarmSystem::Update(entityManager, gameDeltaTime);
		FlockSystem::Update(entityManager, gameDeltaTime);
		GroundMarksSystem::Update(entityManager, gameDeltaTime);
		FoliageSystem::Update(gameDeltaTime);
		BreakableSystem::Update(entityManager, gameDeltaTime);
		ParticleSystem::Update(entityManager, gameDeltaTime);
		EffectSystem::Update(entityManager, gameDeltaTime);
		WeaponTrailSystem::Update(entityManager, gameDeltaTime);
		BonfireSystem::Update(entityManager);
		PickupSystem::Update(entityManager, gameDeltaTime);
		LevelUpSystem::Update(entityManager, EngineTime::deltaTime);
		CurrencySystem::Update(entityManager, gameDeltaTime);
		RespawnSystem::Update(entityManager, gameDeltaTime);
		HUDSystem::Update(entityManager, EngineTime::deltaTime);
		DeveloperCheats::Update(entityManager);
	}

	// After the transforms, so the camera sees where the player and the walls really are
	if (isPlaying)
	{
		FollowCameraSystem::Update(entityManager, EngineTime::deltaTime, lookDelta);

		// After the follow camera: a test's review camera replaces it, and the test's per-frame record sees the final pose
		TestBot::AfterFrame(entityManager, gameDeltaTime, isCutscene);

		// After the follow camera: during a cutscene its camera wins
		CutsceneSystem::Update(entityManager, EngineTime::deltaTime);
	}

	// Keeps collider gizmos following their entities while stopped
	if (!isPlaying)
		CollisionSystem::UpdateColliders(entityManager);

	// After the transforms, so a camera that follows a moving entity is never a frame behind
	UpdateActiveCameraData();

	// After the camera: the game is heard from where it is seen
	if (isPlaying)
		AudioSystem::Update(entityManager, activeCameraData.viewMatrix);

	// Last: the entities scripts removed this frame (no system is in the middle of one now)
	if (isPlaying)
		WorldSpawner::DestroyRequested(entityManager);
}
	
void Scene::Render(Renderer& renderer)
{
	const bool      isPlaying        = IsPlaying();
	const bool      showBoundsGizmos = DebugRenderer::GetShowBoundsGizmos();
	const glm::vec3 boundsGizmoColor = DebugRenderer::GetBoundsGizmoColor();

	SceneData sceneData = activeCameraData;

	// Pixel art: the camera held on the grid of the big pixels, the picture slid by the rest at the end (see
	// EnvironmentComponent::pixelSnapDistance)
	glm::vec2 pixelShift = glm::vec2(0.0f);
	{
		auto& looks = entityManager.GetAllComponents<EnvironmentComponent>();
		const EnvironmentComponent* look = looks.empty() ? nullptr : &looks.front();
		if (isPlaying && look && look->isPostProcessingEnabled && look->GetPixelSize(screenSize.y) > 1 && look->paintRadius <= 0
		    && look->pixelSnapDistance > 0.0f && !PostProcessing::isClassicPixelLook && screenSize.y > 0.0f)
		{
			const float lowHeight = std::ceil(screenSize.y / (float)look->GetPixelSize(screenSize.y));
			const float pixelWorld = 2.0f * look->pixelSnapDistance / (sceneData.projectionMatrix[1][1] * lowHeight);
			const glm::mat4 cameraToWorld = glm::inverse(sceneData.viewMatrix);
			const glm::vec3 right = glm::vec3(cameraToWorld[0]);
			const glm::vec3 up    = glm::vec3(cameraToWorld[1]);
			const glm::vec3 eye   = glm::vec3(cameraToWorld[3]);
			const glm::vec2 along = glm::vec2(glm::dot(eye, right), glm::dot(eye, up)) / pixelWorld;
			const glm::vec2 held  = glm::round(along);
			pixelShift = along - held;
			const glm::vec3 heldEye = eye - (right * pixelShift.x + up * pixelShift.y) * pixelWorld;
			glm::mat4 heldCamera = cameraToWorld;
			heldCamera[3] = glm::vec4(heldEye, 1.0f);
			sceneData.viewMatrix     = glm::inverse(heldCamera);
			sceneData.cameraPosition = heldEye;
		}
	}

	sceneData.directionalLights.clear();
	sceneData.pointLights.clear();
	sceneData.spotlights.clear();

	unsigned int totalEntites = entityManager.GetEntityCount();

	struct MeshRenderItem
	{
		Mesh* mesh;
		Material* material;

		glm::mat4 matrix;
	};

	struct ModelRenderItem
	{
		Model* model;
		const Animator* animator;

		glm::mat4 matrix;
		float emissiveStrength;
		float darkness;
		glm::vec3 glowColor;
		glm::vec3 rimGlow;
		float expression;
		glm::vec3 aura;
		float auraSize;
		float fogAmount;
		float screenDoor;
		glm::vec3 fillLight;
		glm::vec4 stain;
		// The wind bending its cloth (xyz: meters at the bottom, world) and its stretch (top, length, clock, own beat)
		glm::vec4 sway = glm::vec4(0.0f);
		glm::vec4 swayRange = glm::vec4(0.0f);
	};

	struct GizmosDrawItem
	{
		std::array<glm::vec3, BOX_CORNER_COUNT> corners;
		glm::vec3 color;
	};

	std::vector<MeshRenderItem>  litQueue;
	std::vector<MeshRenderItem>  unlitQueue;
	std::vector<MeshRenderItem>  lightSourceQueue;
	std::vector<ModelRenderItem> modelQueue;

	std::vector<GizmosDrawItem>  gizmosQueue;

	// The first directional light that casts shadows
	const DirectionalLightComponent* shadowLight = nullptr;
	glm::vec3 shadowLightDirection = glm::vec3(0.0f, -1.0f, 0.0f);

	for (unsigned int i = 0; i < totalEntites; i++)
	{
		auto* transformComponent        = entityManager.GetComponent<TransformComponent>(i);
		auto* matrixComponent           = entityManager.GetComponent<WorldMatrixComponent>(i);

		auto* directionalLightComponent = entityManager.GetComponent<DirectionalLightComponent>(i);
		auto* pointLightComponent       = entityManager.GetComponent<PointLightComponent>(i);
		auto* spotLightComponent        = entityManager.GetComponent<SpotLightComponent>(i);

		// A light can be a child (the light of a bonfire), so its place in the world comes from its world matrix
		const glm::vec3 worldPosition = matrixComponent ? glm::vec3(matrixComponent->matrix[3])
			: (transformComponent ? transformComponent->position : glm::vec3(0.0f));

		if (directionalLightComponent && transformComponent)
		{
			DirectionalLightData data;

			data.direction   = Sunta::Math::DegreesToDirection(transformComponent->rotation);
			data.color       = directionalLightComponent->color;

			sceneData.directionalLights.push_back(data);

			if (!shadowLight && directionalLightComponent->castsShadows && sceneData.directionalLights.size() == 1)
			{
				shadowLight          = directionalLightComponent;
				shadowLightDirection = data.direction;
			}
		}

		if (pointLightComponent && transformComponent)
		{
			PointLightData data;

			data.position	 = worldPosition;

			data.color		 = pointLightComponent->color;
			data.attenuation = pointLightComponent->attenuation;

			// A flame: a slow breath and a quick stutter, each light at its own pace (its entity number), and a sway
			if (pointLightComponent->flicker > 0.0f)
			{
				const float own     = (float)i * 1.618f;
				const float t       = sceneSeconds;
				const float breath  = glm::sin(t * 2.1f + own) * 0.5f + glm::sin(t * 3.7f + own * 2.3f) * 0.5f;
				const float stutter = glm::sin(t * 13.0f + own * 5.1f) * glm::sin(t * 7.3f + own * 0.7f);
				const float scale   = 1.0f + pointLightComponent->flicker * (breath * 0.18f + stutter * 0.12f);
				data.color.diffuseIntensity  *= scale;
				data.color.specularIntensity *= scale;
				data.position += pointLightComponent->flicker * 0.05f
					* glm::vec3(glm::sin(t * 1.9f + own), glm::sin(t * 2.6f + own * 1.3f) * 0.5f, glm::sin(t * 2.3f + own * 0.4f));
			}

			sceneData.pointLights.push_back(data);
		}

		if (spotLightComponent && transformComponent)
		{
			SpotlightData data;

			data.position		     = worldPosition;
			data.spotlightDirection	 = Sunta::Math::DegreesToDirection(transformComponent->rotation);

			data.innercutOffAngle	 = spotLightComponent->innerCutOffAngle;
			data.outerCutOffAngle	 = spotLightComponent->outerCutOffAngle;

			data.color               = spotLightComponent->color;
			data.attenuation         = spotLightComponent->attenuation;
			
			sceneData.spotlights.push_back(data);
		}

		if (auto* meshComponent = entityManager.GetComponent<MeshComponent>(i))
		{
			if (matrixComponent && meshComponent->isVisible && meshComponent->mesh && meshComponent->material)
			{
				bool isLightSource = directionalLightComponent || pointLightComponent || spotLightComponent;

				MeshRenderItem item = { meshComponent->mesh.get(), meshComponent->material.get(), matrixComponent->matrix };

				if (isLightSource)
					lightSourceQueue.push_back(item);
				else if(item.material->GetShader()->HasFeature(ShaderFeature::Lighting))
					litQueue.push_back(item);
				else
					unlitQueue.push_back(item);
			}
		}

		if (auto* modelComponent = entityManager.GetComponent<ModelComponent>(i))
		{
			if (matrixComponent && modelComponent->isVisible && modelComponent->modelData && modelComponent->modelData->model)
			{
				auto* animatorComponent = entityManager.GetComponent<AnimatorComponent>(i);
				const Animator* animator = animatorComponent ? &animatorComponent->animator : nullptr;

				modelQueue.push_back({ modelComponent->modelData->model.get(), animator, matrixComponent->matrix, modelComponent->emissiveStrength,
					modelComponent->darkness, modelComponent->glowColor, modelComponent->rimGlow, modelComponent->expression,
					modelComponent->aura, modelComponent->auraSize, modelComponent->fogAmount, modelComponent->screenDoor,
					modelComponent->fillLight, modelComponent->stain });
				if (modelComponent->windSway > 0.0f)
				{
					const glm::vec3 place(matrixComponent->matrix[3]);
					// (each banner at its own beat: where it stands)
					modelQueue.back().sway      = glm::vec4(Wind::At(entityManager, place) * modelComponent->windSway, 1.0f);
					modelQueue.back().swayRange = glm::vec4(modelComponent->swayTop, modelComponent->swayLength, Wind::Seconds(),
						place.x * 0.37f + place.z * 0.61f);
				}
			}
		}

		// --- DEBUG: Bounding box used for mouse picking ---
		if (showBoundsGizmos)
		{
			OBB pickingBox;
			if (TryGetEntityWorldPickingBox(i, pickingBox))
				gizmosQueue.push_back({ GetOBBCorners(pickingBox), boundsGizmoColor });
		}

		// A camera is invisible in the game, in the editor its frustum shows where it stands and what it sees
		if (!isPlaying && transformComponent)
		{
			if (auto* cameraComponent = entityManager.GetComponent<CameraComponent>(i))
				gizmosQueue.push_back({ MakeCameraFrustumCorners(*transformComponent, *cameraComponent, aspectRatio), CameraGizmoColor });
		}

		if (auto* hitbox = entityManager.GetComponent<HitboxComponent>(i))
		{
			if (matrixComponent && (DebugRenderer::GetShowWeaponHitboxes() || hitbox->showGizmos))
			{
				const OBB box = MakeWorldOBB(matrixComponent->matrix, hitbox->localOffset, hitbox->halfExtents);
				const glm::vec3 color = CombatSystem::HasJustHit(*hitbox) ? HitboxJustHitColor : HitboxColor;

				gizmosQueue.push_back({ GetOBBCorners(box), color });
			}
		}

		if (auto* boxCollider = entityManager.GetComponent<BoxColliderComponent>(i))
		{
			bool shouldDrawThisGizmos = DebugRenderer::GetShowAllGizmos() || boxCollider->showGizmos;

			if (shouldDrawThisGizmos)
			{
				bool isOverlapping = CollisionSystem::IsEntityOverlapping(i);
				glm::vec3 color = isOverlapping ?
					DebugRenderer::GetGizmosCollideColor() : DebugRenderer::GetGizmosColor();

				gizmosQueue.push_back({ GetOBBCorners(boxCollider->worldOBB), color });
			}
		}

	}

	// The shadows first: everything solid is drawn once more, from the light, into the shadow map
	if (shadowLight)
	{
		ShadowSettings shadowSettings;
		shadowSettings.distance   = shadowLight->shadowDistance;
		shadowSettings.strength   = shadowLight->shadowStrength;
		shadowSettings.softness   = shadowLight->shadowSoftness;
		shadowSettings.resolution = shadowLight->shadowResolution;

		if (ShadowRenderer::Begin(shadowSettings, shadowLightDirection, sceneData))
		{
			for (const auto& item : litQueue)
				ShadowRenderer::DrawMesh(*item.mesh, item.matrix);

			for (const auto& item : modelQueue)
				ShadowRenderer::DrawModel(*item.model, item.matrix, item.animator);

			ShadowRenderer::End(sceneData);
		}
	}

	// The scene's Environment (the first one) decides the sky, the fog and the post-processing
	auto& environments = entityManager.GetAllComponents<EnvironmentComponent>();
	const EnvironmentComponent* environment = environments.empty() ? nullptr : &environments.front();

	// HDR: the scene is drawn into floating point colors and put on the screen at the end, with bloom (PostProcessing)
	// The flashes of light of the effects in the air, as many as the shaders take
	// A big world has more lights than that: the ones nearest the camera are kept (a few places stay free for the
	// flashes of the effects)
	constexpr size_t MaxPointLights   = 32;
	constexpr size_t MaxSceneLights   = 26;
	if (sceneData.pointLights.size() > MaxSceneLights)
	{
		const glm::vec3 eye = sceneData.cameraPosition;
		std::partial_sort(sceneData.pointLights.begin(), sceneData.pointLights.begin() + MaxSceneLights, sceneData.pointLights.end(),
			[&eye](const PointLightData& a, const PointLightData& b) { return glm::dot(a.position - eye, a.position - eye) < glm::dot(b.position - eye, b.position - eye); });
		sceneData.pointLights.resize(MaxSceneLights);
	}
	EffectSystem::AddLights(entityManager, sceneData.pointLights, MaxPointLights);
	Renderer::NewLightingVersion();

	PostProcessSettings postProcessSettings;
	bool isPostProcessingWanted = true;

	if (environment)
	{
		isPostProcessingWanted              = environment->isPostProcessingEnabled;
		postProcessSettings.exposure        = environment->exposure;
		postProcessSettings.isBloomEnabled  = environment->isBloomEnabled;
		postProcessSettings.bloomThreshold  = environment->bloomThreshold;
		postProcessSettings.bloomIntensity  = environment->bloomIntensity;
		postProcessSettings.bloomBlurPasses = environment->bloomBlurPasses;
		PostProcessing::hitKickPerShake     = environment->hitImpactFrame;
		postProcessSettings.pixelSize       = environment->GetPixelSize(screenSize.y);
		postProcessSettings.paletteLevels   = environment->paletteLevels;
		postProcessSettings.ditherStrength  = environment->ditherStrength;
		postProcessSettings.outlineStrength = environment->outlineStrength;
		postProcessSettings.outlineColor    = environment->outlineColor;
		postProcessSettings.hueShift        = environment->hueShift;
		postProcessSettings.shadowHue       = environment->shadowHue;
		postProcessSettings.lightHue        = environment->lightHue;
		postProcessSettings.cleanLines      = environment->cleanLines;
		postProcessSettings.removeOrphans   = environment->removeOrphans;
		postProcessSettings.pixelShift      = pixelShift;
		postProcessSettings.paletteHysteresis = environment->paletteHysteresis;
		postProcessSettings.paletteTemporal   = environment->paletteTemporal;
		postProcessSettings.viewProjection  = sceneData.projectionMatrix * sceneData.viewMatrix;
		if (PostProcessing::isClassicPixelLook)
		{
			postProcessSettings.pixelSize       = 4;
			postProcessSettings.paletteLevels   = 16;
			postProcessSettings.ditherStrength  = 0.0f;
			postProcessSettings.outlineStrength = 0.7f;
		}
		postProcessSettings.outlineFog      = environment->isFogEnabled ? environment->fogDensity : 0.0f;
		postProcessSettings.depthFromProjection = glm::vec2(sceneData.projectionMatrix[2][2], sceneData.projectionMatrix[3][2]);
		postProcessSettings.paintRadius     = environment->paintRadius;
		postProcessSettings.saturation      = environment->saturation;
		postProcessSettings.contrast        = environment->contrast;
		postProcessSettings.colorTint       = environment->colorTint;
		postProcessSettings.vignette        = environment->vignette;
		postProcessSettings.antiAliasing     = environment->antiAliasing;
		postProcessSettings.ambientOcclusion = environment->ambientOcclusion;
		postProcessSettings.occlusionRadius  = environment->occlusionRadius;
		postProcessSettings.pixelsPerMeter   = screenSize.y * 0.5f * sceneData.projectionMatrix[1][1];
		postProcessSettings.lightShafts      = environment->lightShafts;
		postProcessSettings.sharpen          = environment->sharpen;
		postProcessSettings.filmGrain        = environment->filmGrain;
		// (looked up only when the name changes: a missing one is reported once, not every frame)
		static std::string screenShaderName;
		static std::shared_ptr<Shader> screenShader;
		if (environment->screenShader != screenShaderName)
		{
			screenShaderName = environment->screenShader;
			screenShader = screenShaderName.empty() ? nullptr : ResourceManager::GetShaderData(screenShaderName);
		}
		postProcessSettings.screenShader = screenShader;
		if (shadowLight && environment->lightShafts > 0.0f)
		{
			// Where the light comes from, far out along it, on the screen
			const glm::vec4 towardsLight = sceneData.projectionMatrix * sceneData.viewMatrix * glm::vec4(-shadowLightDirection * 1000.0f, 0.0f);
			const glm::vec3 viewDirection = glm::vec3(sceneData.viewMatrix * glm::vec4(-shadowLightDirection, 0.0f));
			const float facing = glm::clamp(-viewDirection.z, 0.0f, 1.0f);
			if (towardsLight.w > 0.0001f)
				postProcessSettings.lightOnScreen = glm::vec3(glm::vec2(towardsLight) / towardsLight.w * 0.5f + 0.5f, facing);
			else
				postProcessSettings.lightOnScreen = glm::vec3(0.5f, 0.5f, 0.0f);
			postProcessSettings.lightShaftColor = shadowLight->color.diffuseIntensity;
		}
	}

	const glm::vec4 background = Renderer::GetClearColor();
	const bool isPostProcessing = isPostProcessingWanted
		&& PostProcessing::Begin((int)screenSize.x, (int)screenSize.y, background.r, background.g, background.b);
	Renderer::screenDoorCellPixels = isPostProcessing ? (float)std::max(1, postProcessSettings.pixelSize) : 1.0f;

	// The sky first, behind everything, and the fog of every lit thing
	if (environment)
	{
		if (environment->isFogEnabled)
		{
			sceneData.fogColor   = environment->fogColor;
			sceneData.fogDensity = environment->fogDensity;
		}
		const float cloudRadians = glm::radians(environment->cloudAngle);
		sceneData.cloudShadow = glm::vec4(environment->cloudShadow, glm::max(environment->cloudSize, 1.0f),
			glm::cos(cloudRadians) * environment->cloudSpeed, glm::sin(cloudRadians) * environment->cloudSpeed);
		sceneData.cloudTime   = sceneSeconds;
		sceneData.textureDetail = glm::vec3(environment->textureBlur, environment->textureDetail, environment->nearCameraFade);

		SkyboxRenderer::Draw(environment->skyboxFolder, sceneData.viewMatrix, sceneData.projectionMatrix, environment->skyBrightness);
	}

	for (const auto& item : lightSourceQueue)
		renderer.DrawLigthSource(*item.mesh, *item.material->GetShader(), item.matrix, sceneData);

	for (const auto& item : litQueue)
		renderer.DrawMesh(*item.mesh, *item.material, item.matrix, sceneData);

	for (const auto& item : unlitQueue)
		renderer.DrawMesh(*item.mesh, *item.material, item.matrix, sceneData);

	// The solid parts first; the see-through (crystal) ones once all of it is drawn, showing it through themselves
	bool hasSeeThrough = false;
	for (const auto& item : modelQueue)
	{
		const bool seeThrough = isPostProcessing && Renderer::HasSeeThroughParts(*item.model);
		hasSeeThrough = hasSeeThrough || seeThrough;
		Renderer::SetModelSway(item.sway, item.swayRange);
		renderer.DrawModel(*item.model, item.matrix, sceneData, item.animator, item.emissiveStrength, item.darkness, item.glowColor,
			item.rimGlow, item.expression, seeThrough ? Renderer::ModelParts::Solid : Renderer::ModelParts::All, item.fogAmount,
			item.screenDoor, item.fillLight, item.stain);
	}
	if (hasSeeThrough)
	{
		// (without a copy they are drawn milky, as before)
		PostProcessing::CopySceneForSeeThrough();
		for (const auto& item : modelQueue)
			if (Renderer::HasSeeThroughParts(*item.model))
			{
				Renderer::SetModelSway(item.sway, item.swayRange);
				renderer.DrawModel(*item.model, item.matrix, sceneData, item.animator, item.emissiveStrength, item.darkness,
					item.glowColor, item.rimGlow, item.expression, Renderer::ModelParts::SeeThrough, item.fogAmount, item.screenDoor,
					item.fillLight, item.stain);
			}
	}
	Renderer::SetModelSway(glm::vec4(0.0f), glm::vec4(0.0f));

	// The auras around the figures that have one: light, after everything solid
	for (const auto& item : modelQueue)
		if (item.aura.x + item.aura.y + item.aura.z > 0.001f)
			renderer.DrawModelAura(*item.model, item.matrix, sceneData, item.animator, item.aura, item.auraSize);

	// The swarms: thousands of solid copies, then the streaks of light behind the falling ones
	SwarmSystem::Draw(entityManager, sceneData);

	// What the fights left on the ground (before the grass: the blades stand over it)
	GroundMarksSystem::Draw(entityManager, sceneData);
	// Grass and flowers near the camera, swaying
	FoliageSystem::Draw(entityManager, sceneData, sceneSeconds);
	// The birds that live around the world
	FlockSystem::Draw(entityManager, sceneData, sceneSeconds);

	// The balls of liquid bend the sky of the scene: after the solid things (they are a little see-through)
	sceneSeconds += EngineTime::deltaTime;
	LiquidOrbRenderer::Draw(entityManager, sceneData.viewMatrix, sceneData.projectionMatrix, sceneData.cameraPosition,
		environment ? environment->skyboxFolder : std::string(), environment ? environment->skyBrightness : 1.0f, sceneSeconds);

	// After everything solid: the specks are hidden behind walls, but never hide what is behind them
	ParticleSystem::Draw(entityManager, sceneData.viewMatrix, sceneData.projectionMatrix, sceneData.cameraPosition, sceneData.fogDensity);
	EffectSystem::Draw(entityManager, sceneData, sceneSeconds);
	WeaponTrailSystem::Draw(entityManager, sceneData.viewMatrix, sceneData.projectionMatrix);

	for (const auto& item : gizmosQueue)
		DebugRenderer::DrawBoxWireframe(item.corners, item.color, sceneData);

	if (isPlaying)
	{
		for (const LockOnSystem::SightRay& sightRay : LockOnSystem::GetSightRays())
			DrawSightRay(sightRay, sceneData);
	}

	// The cameras of the cutscenes (View > Show Cutscene Camera Paths): a cross at each point, the curve flown along,
	// and a line from its start to what it looks at
	if (!isPlaying && DebugRenderer::GetShowCutscenePaths())
	{
		for (const CutsceneSystem::ShotPath& path : CutsceneSystem::GetShotPaths(entityManager))
		{
			for (const glm::vec3& point : path.points)
				DebugRenderer::DrawCross(point, CutscenePointHalfSize, CutscenePointColor, sceneData);
			for (size_t i = 1; i < path.curve.size(); i++)
				DebugRenderer::DrawLine(path.curve[i - 1], path.curve[i], CutscenePathColor, sceneData);
			if (path.hasLookAt)
				DebugRenderer::DrawLine(path.points.front(), path.lookAt, CutsceneLookColor, sceneData);
		}
	}

	// The finished scene on the screen, then the HUD over it (the HUD is neither tone mapped nor glowing)
	if (isPostProcessing)
		PostProcessing::End(postProcessSettings);

	if (isPlaying)
	{
		// Last: the HUD is drawn over the whole scene
		const HUDArea hudArea = hasHUDArea ? HUDArea{ hudAreaTopLeft, hudAreaSize } : HUDArea{ glm::vec2(0.0f), screenSize };
		// (the bars of a cutscene are drawn as long as they are shown: they ease out over the game, which comes back
		// with its HUD only once no next shot followed)
		if (!CutsceneSystem::IsPlaying(entityManager) && !CutsceneSystem::IsBetweenShots() && !DeveloperCheats::isHUDHidden)
			HUDSystem::Draw(entityManager, sceneData.projectionMatrix * sceneData.viewMatrix, screenSize, hudArea);

		// Over the game and its HUD, also over a cutscene's picture: a flash of the whole screen asked for by a script -
		// but under a cutscene's black bars (a beat's flash lit them grey) and its title and skip hint (on the bars)
		HUDSystem::DrawScreenFlash(screenSize);
		CutsceneSystem::DrawBars(entityManager, screenSize, hudArea.topLeft, hudArea.size);
		CutsceneSystem::DrawOverlay(entityManager, screenSize, hudArea.topLeft, hudArea.size);

		UIRenderer::Begin(screenSize);
		if (!CutsceneSystem::IsPlaying(entityManager) && !InventoryScreen::IsOpen() && !DeveloperCheats::isHUDHidden)
			Narration::Draw(hudArea.topLeft, hudArea.size);
		InventoryScreen::Draw(entityManager, hudArea.topLeft, hudArea.size);
		PauseMenu::Draw(hudArea.topLeft, hudArea.size);
		UIRenderer::End();
	}

}

bool Scene::TryGetEntityWorldPickingBox(unsigned int entity, OBB& outBox)
{
	auto* worldMatrixComponent = entityManager.GetComponent<WorldMatrixComponent>(entity);
	if (!worldMatrixComponent)
		return false;

	glm::vec3 localBoundsMin;
	glm::vec3 localBoundsMax;

	if (auto* meshComponent = entityManager.GetComponent<MeshComponent>(entity))
	{
		if (!meshComponent->isVisible || !meshComponent->mesh)
			return false;

		localBoundsMin = meshComponent->mesh->GetLocalBoundsMin();
		localBoundsMax = meshComponent->mesh->GetLocalBoundsMax();
	}
	else if (auto* modelComponent = entityManager.GetComponent<ModelComponent>(entity))
	{
		if (!modelComponent->isVisible || !modelComponent->modelData || !modelComponent->modelData->model)
			return false;

		localBoundsMin = modelComponent->modelData->model->GetLocalBoundsMin();
		localBoundsMax = modelComponent->modelData->model->GetLocalBoundsMax();
	}
	else if (entityManager.GetComponent<CameraComponent>(entity))
	{
		localBoundsMin = CameraPickingBoxMin;
		localBoundsMax = CameraPickingBoxMax;
	}
	else
	{
		return false;
	}

	glm::vec3 localCenter      = (localBoundsMin + localBoundsMax) * 0.5f;
	glm::vec3 localHalfExtents = (localBoundsMax - localBoundsMin) * 0.5f;

	outBox = MakeWorldOBB(worldMatrixComponent->matrix, localCenter, localHalfExtents);
	return true;
}

bool Scene::TryFindClosestEntityHitByRay(const Ray& ray, unsigned int& outEntityID, float& outDistance)
{
	bool hitAnyEntity = false;
	outDistance = std::numeric_limits<float>::max();

	unsigned int totalEntities = entityManager.GetEntityCount();
	for (unsigned int entity = 0; entity < totalEntities; entity++)
	{
		OBB pickingBox;
		if (!TryGetEntityWorldPickingBox(entity, pickingBox))
			continue;

		float hitDistance = 0.0f;
		if (!RayIntersectsOBB(ray, pickingBox, hitDistance))
			continue;

		if (hitDistance < outDistance)
		{
			outDistance = hitDistance;
			outEntityID = entity;
			hitAnyEntity = true;
		}
	}

	return hitAnyEntity;
}

int Scene::GetEntityUnderMouse(const glm::vec2& mousePosition, float viewportWidth, float viewportHeight)
{
	Ray ray = Camera::ScreenPointToRay(mousePosition, viewportWidth, viewportHeight, GetViewMatrix(), GetProjectionMatrix());

	unsigned int hitEntityID = 0;
	float        hitDistance = 0.0f;

	if (TryFindClosestEntityHitByRay(ray, hitEntityID, hitDistance))
		return static_cast<int>(hitEntityID);

	return -1;
}

glm::vec3 Scene::GetWorldPositionUnderMouse(const glm::vec2& mousePosition, float viewportWidth, float viewportHeight)
{
	Ray ray = Camera::ScreenPointToRay(mousePosition, viewportWidth, viewportHeight, GetViewMatrix(), GetProjectionMatrix());

	// The mouse is over an entity: use the point on its surface
	unsigned int hitEntityID = 0;
	float        hitDistance = 0.0f;
	if (TryFindClosestEntityHitByRay(ray, hitEntityID, hitDistance))
		return ray.origin + ray.direction * hitDistance;

	// The mouse is over empty space: use a point at a fixed distance from the camera, along the ray
	constexpr float DISTANCE_WHEN_NOTHING_IS_HIT = 10.0f;
	return ray.origin + ray.direction * DISTANCE_WHEN_NOTHING_IS_HIT;
}

void Scene::BeginPlay()
{
	InputBindings::Load();
	PauseMenu::Reset();
	InventoryScreen::Reset();
	Narration::Reset();
	CollisionSystem::Reset();
	LockOnSystem::ClearSightRays();

	// A scene loaded just now has the names of its models, the models themselves are found here.
	// The checks below look at the models (animations, bones), so they must already be there
	Systems::SyncMeshComponents(entityManager);
	Systems::SyncModelComponents(entityManager);

	CharacterControllerSystem::ReportProblemsBeforePlay(entityManager);
	FollowCameraSystem::ReportProblemsBeforePlay(entityManager);
	CharacterAnimationSystem::ReportProblemsBeforePlay(entityManager);
	CharacterActionsSystem::ReportProblemsBeforePlay(entityManager);
	CombatSystem::ReportProblemsBeforePlay(entityManager);
	SpellSystem::ReportProblemsBeforePlay(entityManager);
	EnemySystem::ReportProblemsBeforePlay(entityManager);

	// The level points raise the maximum health and stamina before they are filled
	LevelUpSystem::PrepareForPlay(entityManager);

	// Everyone starts alive, rested and at home
	CombatSystem::PrepareForPlay(entityManager);
	StaminaSystem::PrepareForPlay(entityManager);
	EnemySystem::PrepareForPlay(entityManager);
	HUDSystem::PrepareForPlay(entityManager);
	BonfireSystem::PrepareForPlay(entityManager);
	MountSystem::PrepareForPlay(entityManager);
	TetherSystem::PrepareForPlay(entityManager);
	MovingSurfaceSystem::PrepareForPlay(entityManager);
	ClimbSystem::PrepareForPlay(entityManager);
	WeaponFormsSystem::PrepareForPlay(entityManager);
	PreparationSystem::PrepareForPlay(entityManager);
	PickupSystem::PrepareForPlay(entityManager);
	TerrainSystem::PrepareForPlay(entityManager);
	FoliageSystem::PrepareForPlay(entityManager);
	FlockSystem::PrepareForPlay(entityManager);
	GroundMarksSystem::PrepareForPlay(entityManager);
	BreakableSystem::PrepareForPlay(entityManager);
	RespawnSystem::PrepareForPlay(entityManager);
	BossSystem::PrepareForPlay(entityManager);
	ParticleSystem::Clear(entityManager);
	SwarmSystem::Clear(entityManager);
	EffectSystem::Clear(entityManager);
	WeaponTrailSystem::Clear(entityManager);
	SpellSystem::Clear(entityManager);
	TimeScaleSystem::Reset();
	CutsceneSystem::PrepareForPlay(entityManager);
	CharacterSoundsSystem::PrepareForPlay(entityManager);
	HealingFlaskSystem::PrepareForPlay(entityManager);
	CurrencySystem::PrepareForPlay(entityManager);
	AudioSystem::PrepareForPlay(entityManager);
	playState = PlayState::Playing;

	CameraComponent* cameraComponent = nullptr;
	TransformComponent* cameraTransform = nullptr;
	if (!TryFindActiveSceneCamera(cameraComponent, cameraTransform))
		SUNTA_ENGINE_LOG_WARNING("Scene: There is no active Camera component, the game uses the free camera. Add a Camera component to an entity");

	// The first frame of the game is already drawn from the camera of the scene
	UpdateActiveCameraData();
}

bool Scene::TryFindActiveSceneCamera(CameraComponent*& outCamera, TransformComponent*& outTransform)
{
	for (CameraComponent& cameraComponent : entityManager.GetAllComponents<CameraComponent>())
	{
		if (!cameraComponent.isActive)
			continue;

		const unsigned int entity = entityManager.GetEntityIDForComponent(cameraComponent);

		TransformComponent* transform = entityManager.GetComponent<TransformComponent>(entity);
		if (!transform)
			continue;

		outCamera    = &cameraComponent;
		outTransform = transform;
		return true;
	}

	return false;
}

bool Scene::ShouldUseSceneCamera()
{
	if (!IsPlaying())
		return false;

	CameraComponent*    cameraComponent = nullptr;
	TransformComponent* cameraTransform = nullptr;

	return TryFindActiveSceneCamera(cameraComponent, cameraTransform);
}

void Scene::UpdateActiveCameraData()
{
	CameraComponent*    cameraComponent = nullptr;
	TransformComponent* cameraTransform = nullptr;

	if (IsPlaying() && TryFindActiveSceneCamera(cameraComponent, cameraTransform))
	{
		activeCameraData.viewMatrix       = MakeCameraViewMatrix(*cameraTransform);
		activeCameraData.projectionMatrix = MakeCameraProjectionMatrix(*cameraComponent, aspectRatio);
		activeCameraData.cameraPosition   = cameraTransform->position;
		return;
	}

	const SceneData freeCameraData = camera.GetSceneData();

	activeCameraData.viewMatrix       = freeCameraData.viewMatrix;
	activeCameraData.projectionMatrix = freeCameraData.projectionMatrix;
	activeCameraData.cameraPosition   = freeCameraData.cameraPosition;
}

void Scene::AlignEntityWithEditorCamera(unsigned int entityID)
{
	TransformComponent* transform = entityManager.GetComponent<TransformComponent>(entityID);
	if (!transform)
		return;

	transform->position           = camera.GetPosition();
	transform->rotationQuaternion = camera.GetRotation();
	transform->SyncEulerFromQuaternion();
	transform->isDirty            = true;
}

void Scene::SetHUDArea(const glm::vec2& topLeft, const glm::vec2& size)
{
	hudAreaTopLeft = topLeft;
	hudAreaSize    = size;
	hasHUDArea     = true;
}

void Scene::EndPlay()
{
	PauseMenu::Reset();
	InventoryScreen::Reset();
	Narration::Reset();
	AudioSystem::StopAll(entityManager);
	playState = PlayState::Stopped;
}

void Scene::Clear()
{
	AudioSystem::StopAll(entityManager);
	entityManager.Clear();
}

}
