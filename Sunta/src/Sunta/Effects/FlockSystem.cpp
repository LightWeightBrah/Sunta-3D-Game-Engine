#include "Core/SuntaPreCompiled.h"
#include "FlockSystem.h"

#include <map>
#include <random>
#include <unordered_map>
#include <vector>
#include <glm/glm.hpp>

#include "FlockComponent.h"
#include "Core/Log.h"
#include "Core/ResourceManager.h"
#include "Core/VirtualFileSystem.h"
#include "ECS/Component.h"
#include "ECS/EntityManager.h"
#include "Gameplay/CharacterActionsComponent.h"
#include "Gameplay/HealthComponent.h"
#include "Gameplay/TerrainSystem.h"
#include "Renderer/ElementBuffer.h"
#include "Renderer/InstancedDrawer.h"
#include "Renderer/Material.h"
#include "Renderer/Model.h"
#include "Renderer/Renderer.h"
#include "Renderer/RendererDevice.h"
#include "Renderer/Shader.h"
#include "Renderer/Texture.h"
#include "Renderer/VertexBuffer.h"
#include "Renderer/VertexLayouts.h"
#include "Scene/SceneData.h"

namespace Sunta
{

namespace
{

constexpr const char* ShaderPath = "@engine/Shaders/Flock.shader";
constexpr unsigned int DiffuseSlot = 0;
// Faster than this (m/s) a character is running or riding: the birds take fright from 'alarmDistance'
constexpr float AlarmSpeed = 3.5f;
// The longest any bird waits before following the first ones up (seconds)
constexpr float MostDelay = 0.45f;
// Sitting birds that are this close to their home are settled (they land, then peck)
constexpr float LandedDistance = 0.05f;

struct FlockDrawer
{
	std::unique_ptr<InstancedDrawer> drawer;
	std::shared_ptr<Texture>         diffuse;
};

// Each bird drawn: its place and size, its yaw, how much it flies (0 sitting .. 1 wings beating), its wing phase,
// its body's pitch (a peck, a climb)
struct Instance
{
	glm::vec4 placeAndSize;
	glm::vec4 yawFlightPhasePitch;
};

std::map<std::string, FlockDrawer>& GetDrawers()
{
	static std::map<std::string, FlockDrawer> drawers;
	return drawers;
}

std::shared_ptr<Shader>& GetShader() { static std::shared_ptr<Shader> shader; return shader; }

FlockDrawer* FindDrawer(const std::string& modelName)
{
	auto& drawers = GetDrawers();
	auto found = drawers.find(modelName);
	if (found != drawers.end())
		return found->second.drawer ? &found->second : nullptr;

	FlockDrawer& entry = drawers[modelName];
	std::shared_ptr<ModelData> modelData = ResourceManager::GetModelData(modelName);
	if (!modelData || !modelData->model || modelData->model->GetStaticIndices().empty())
	{
		SUNTA_ENGINE_LOG_ERROR("Flock: the model '{0}' can't be used (missing, or it has bones)", modelName);
		return nullptr;
	}

	const Model& model = *modelData->model;
	RendererDevice& rendererDevice = Renderer::GetDevice();

	BufferDescriptor vertexDescriptor;
	vertexDescriptor.data = model.GetStaticVertices().data();
	vertexDescriptor.size = (unsigned int)(model.GetStaticVertices().size() * sizeof(StaticVertex));
	auto vertices = rendererDevice.CreateVertexBuffer(vertexDescriptor);
	vertices->SetLayout(VertexLayouts::GetStaticLayout());

	BufferDescriptor triangleDescriptor;
	triangleDescriptor.data = model.GetStaticIndices().data();
	triangleDescriptor.size = (unsigned int)(model.GetStaticIndices().size() * sizeof(unsigned int));
	auto triangles = rendererDevice.CreateElementBuffer(triangleDescriptor);

	const BufferLayout instanceLayout
	{
		{ ShaderDataType::Float4, "iPlaceSize", false, true },
		{ ShaderDataType::Float4, "iYawFlightPhasePitch", false, true }
	};
	entry.drawer = std::make_unique<InstancedDrawer>(vertices, triangles, instanceLayout);

	for (const SubMesh& subMesh : model.GetSubMeshes())
	{
		if (subMesh.material && !subMesh.material->GetDiffuseMaps().empty())
		{
			entry.diffuse = subMesh.material->GetDiffuseMaps().front();
			break;
		}
	}
	return &entry;
}

float GroundAt(EntityManager& entityManager, float x, float z, float fallback)
{
	float ground = fallback;
	if (TerrainSystem::TryGetHeight(entityManager, x, z, ground))
		return ground;
	return fallback;
}

void SitDown(EntityManager& entityManager, FlockComponent& flock, const glm::vec3& center)
{
	flock.birds.clear();
	std::mt19937 random((unsigned int)flock.seed);
	std::uniform_real_distribution<float> unit(0.0f, 1.0f);
	const int count = glm::clamp(flock.count, 0, FlockComponent::MaxCount);
	for (int i = 0; i < count; ++i)
	{
		FlockComponent::Bird bird;
		const float angle  = unit(random) * 6.2831853f;
		const float reach  = std::sqrt(unit(random)) * flock.areaRadius;
		bird.home     = center + glm::vec3(std::cos(angle) * reach, 0.0f, std::sin(angle) * reach);
		bird.home.y   = GroundAt(entityManager, bird.home.x, bird.home.z, center.y);
		// (a creature of the ground keeps to the floor it lives on: the terrain may be the hill over its crypt)
		if (flock.isGround && std::abs(bird.home.y - center.y) > 0.6f)
			bird.home.y = center.y;
		bird.position = bird.home;
		bird.yaw      = unit(random) * 6.2831853f;
		bird.delay    = unit(random) * MostDelay;
		bird.angle    = unit(random) * 6.2831853f;
		bird.peck     = 0.5f + unit(random) * 3.0f;
		bird.phase    = unit(random) * 6.2831853f;
		flock.birds.push_back(bird);
	}
	flock.state       = FlockComponent::State::Sitting;
	flock.stateTime   = 0.0f;
	flock.isScattered = true;
}

// Where the characters were last frame (for their speed)
std::unordered_map<unsigned int, glm::vec3>& LastPlaces()
{
	static std::unordered_map<unsigned int, glm::vec3> places;
	return places;
}

// Is anyone near enough to frighten the flock? 'outFrom': where the nearest fright comes from
bool IsDisturbed(EntityManager& entityManager, const FlockComponent& flock, const glm::vec3& center, float deltaTime,
	glm::vec3& outFrom)
{
	bool isDisturbed = false;
	float nearest = 1e9f;
	auto& lastPlaces = LastPlaces();
	for (CharacterActionsComponent& actions : entityManager.GetAllComponents<CharacterActionsComponent>())
	{
		const unsigned int id = entityManager.GetEntityIDForComponent(actions);
		const TransformComponent* body = entityManager.GetComponent<TransformComponent>(id);
		const HealthComponent* health = entityManager.GetComponent<HealthComponent>(id);
		if (!body || (health && health->isDead))
			continue;
		const glm::vec3 place = body->position;
		float speed = 0.0f;
		auto last = lastPlaces.find(id);
		if (last != lastPlaces.end() && deltaTime > 0.0f)
			speed = glm::length(glm::vec2(place.x - last->second.x, place.z - last->second.z)) / deltaTime;
		const float distance = glm::length(glm::vec2(place.x - center.x, place.z - center.z));
		const bool isLoud = speed > AlarmSpeed || actions.IsAttacking();
		const float reach = isLoud ? flock.alarmDistance : flock.fleeDistance;
		if (distance < reach + flock.areaRadius && distance < nearest)
		{
			nearest = distance;
			outFrom = place;
			isDisturbed = true;
		}
	}
	return isDisturbed;
}

bool IsQuiet(EntityManager& entityManager, const FlockComponent& flock, const glm::vec3& center)
{
	for (CharacterActionsComponent& actions : entityManager.GetAllComponents<CharacterActionsComponent>())
	{
		const unsigned int id = entityManager.GetEntityIDForComponent(actions);
		const TransformComponent* body = entityManager.GetComponent<TransformComponent>(id);
		const HealthComponent* health = entityManager.GetComponent<HealthComponent>(id);
		if (!body || (health && health->isDead))
			continue;
		if (glm::length(glm::vec2(body->position.x - center.x, body->position.z - center.z)) < flock.alarmDistance + flock.areaRadius)
			return false;
	}
	return true;
}

float TurnTowards(float yaw, const glm::vec3& direction, float most)
{
	if (glm::length(glm::vec2(direction.x, direction.z)) < 0.001f)
		return yaw;
	const float target = std::atan2(direction.x, direction.z);
	float turn = target - yaw;
	while (turn > 3.14159265f) turn -= 6.2831853f;
	while (turn < -3.14159265f) turn += 6.2831853f;
	return yaw + glm::clamp(turn, -most, most);
}

// The floor under a creature of the ground: the terrain only near its home's height (a crypt lies under the hills)
float FloorAt(EntityManager& entityManager, float x, float z, float homeHeight)
{
	const float ground = GroundAt(entityManager, x, z, homeHeight);
	return std::abs(ground - homeHeight) < 0.6f ? ground : homeHeight;
}

// A creature of the ground while startled (running for its hole, then hidden) or coming back home
void UpdateGroundCreature(EntityManager& entityManager, FlockComponent& flock, FlockComponent::Bird& bird, float deltaTime)
{
	bird.flight = 0.0f;
	bird.hop    = 0.0f;
	if (flock.state == FlockComponent::State::Fleeing)
	{
		if (bird.isHidden || flock.stateTime < bird.delay * 0.4f)
			return;
		if (flock.stateTime > bird.delay * 0.4f + flock.hideSeconds)
		{
			bird.isHidden = true;
			return;
		}
		// Away from the fright, zigzagging (each at its own beat)
		glm::vec3 away = bird.position - flock.fleeFrom;
		away.y = 0.0f;
		away = glm::length(away) > 0.01f ? glm::normalize(away) : glm::vec3(0.0f, 0.0f, 1.0f);
		const float zig = std::sin(flock.stateTime * 11.0f + bird.phase * 6.2831853f) * 0.7f;
		const glm::vec3 direction = glm::normalize(away + glm::vec3(-away.z, 0.0f, away.x) * zig);
		bird.position += direction * flock.flySpeed * deltaTime;
		bird.position.y = FloorAt(entityManager, bird.position.x, bird.position.z, bird.home.y);
		bird.yaw = std::atan2(direction.x, direction.z);
		return;
	}
	// Coming back: out of a hole at the edge of the place, then a scurry home in short dashes
	if (bird.isHidden)
	{
		bird.isHidden = false;
		const float side = bird.phase * 6.2831853f;
		bird.position = bird.home + glm::vec3(std::sin(side), 0.0f, std::cos(side)) * glm::max(flock.areaRadius * 1.6f, 1.5f);
		bird.position.y = FloorAt(entityManager, bird.position.x, bird.position.z, bird.home.y);
		bird.delay = flock.stateTime + std::fmod(bird.phase, 1.0f) * 3.0f;
	}
	if (flock.stateTime < bird.delay)
		return;
	glm::vec3 toHome = bird.home - bird.position;
	toHome.y = 0.0f;
	const float distance = glm::length(toHome);
	if (distance < 0.05f)
	{
		bird.position = bird.home;
		return;
	}
	const bool dashing = std::fmod(flock.stateTime * 1.3f + bird.phase, 1.0f) < 0.55f;
	if (!dashing)
		return;
	bird.position += toHome / distance * glm::min(flock.flySpeed * 0.6f * deltaTime, distance);
	bird.position.y = FloorAt(entityManager, bird.position.x, bird.position.z, bird.home.y);
	bird.yaw = std::atan2(toHome.x, toHome.z);
}

void UpdateFlock(EntityManager& entityManager, FlockComponent& flock, const glm::vec3& center, float deltaTime)
{
	flock.stateTime += deltaTime;
	glm::vec3 from;
	const bool isDisturbed = IsDisturbed(entityManager, flock, center, deltaTime, from);

	if (flock.state != FlockComponent::State::Fleeing && isDisturbed)
	{
		flock.state     = FlockComponent::State::Fleeing;
		flock.stateTime = 0.0f;
		flock.fleeFrom  = from;
		SUNTA_ENGINE_LOG_INFO("Flock: the birds take fright (from {0}, {1})", (int)from.x, (int)from.z);
	}
	else if (flock.state == FlockComponent::State::Fleeing && flock.stateTime > flock.returnSeconds
		&& IsQuiet(entityManager, flock, center))
	{
		flock.state     = FlockComponent::State::Landing;
		flock.stateTime = 0.0f;
		SUNTA_ENGINE_LOG_INFO("Flock: the birds come down again");
	}

	const glm::vec3 skyCenter = center + glm::vec3(0.0f, flock.circleHeight, 0.0f);
	for (FlockComponent::Bird& bird : flock.birds)
	{
		if (flock.isGround && flock.state != FlockComponent::State::Sitting)
		{
			UpdateGroundCreature(entityManager, flock, bird, deltaTime);
			continue;
		}
		if (flock.state == FlockComponent::State::Fleeing)
		{
			if (flock.stateTime < bird.delay)
			{
				bird.hop = 0.0f;
				continue;
			}
			// Up and away from the fright at first, then round the circle high over the place
			bird.flight = glm::min(bird.flight + deltaTime * 6.0f, 1.0f);
			bird.angle += deltaTime * flock.flySpeed / glm::max(flock.circleRadius, 1.0f);
			const glm::vec3 onCircle = skyCenter + glm::vec3(std::cos(bird.angle), 0.15f * std::sin(bird.angle * 2.0f + bird.phase),
				std::sin(bird.angle)) * glm::vec3(flock.circleRadius, 2.0f, flock.circleRadius);
			glm::vec3 wanted = glm::normalize(onCircle - bird.position + glm::vec3(0.0f, 0.001f, 0.0f)) * flock.flySpeed;
			if (flock.stateTime < bird.delay + 0.8f)
			{
				glm::vec3 away = bird.position - flock.fleeFrom;
				away.y = 0.0f;
				away = glm::length(away) > 0.01f ? glm::normalize(away) : glm::vec3(0.0f, 0.0f, 1.0f);
				wanted = (away * 0.8f + glm::vec3(0.0f, 1.0f, 0.0f)) * flock.flySpeed;
			}
			bird.velocity += (wanted - bird.velocity) * glm::min(deltaTime * 3.0f, 1.0f);
			bird.position += bird.velocity * deltaTime;
			bird.yaw = TurnTowards(bird.yaw, bird.velocity, deltaTime * 6.0f);
			continue;
		}

		if (flock.state == FlockComponent::State::Landing && bird.flight > 0.0f)
		{
			// A glide down to its place, the wings beating less as it comes near, a last flap over the ground
			glm::vec3 toHome = bird.home - bird.position;
			const float distance = glm::length(toHome);
			if (distance < LandedDistance + 0.02f)
			{
				bird.position = bird.home;
				bird.velocity = glm::vec3(0.0f);
				bird.flight   = 0.0f;
				continue;
			}
			const float speed = glm::min(flock.flySpeed, 0.6f + distance * 1.2f);
			const glm::vec3 wanted = toHome / distance * speed;
			bird.velocity += (wanted - bird.velocity) * glm::min(deltaTime * 4.0f, 1.0f);
			bird.position += bird.velocity * deltaTime;
			if (glm::length(bird.home - bird.position) > distance)
				bird.position = bird.home;
			bird.yaw    = TurnTowards(bird.yaw, bird.velocity, deltaTime * 5.0f);
			bird.flight = glm::clamp(0.35f + distance * 0.2f, 0.35f, 1.0f);
			continue;
		}

		// Sitting: a hop to a side now and then, a peck at the ground, a turn of the head
		bird.flight = 0.0f;
		bird.peck  -= deltaTime;
		if (bird.hop > 0.0f)
			bird.hop = glm::max(bird.hop - deltaTime, 0.0f);
		if (bird.peck <= 0.0f)
		{
			const float pick = std::fmod(bird.phase * 7.13f + flock.stateTime * 1.7f, 1.0f);
			bird.peck = 0.8f + std::fmod(bird.phase * 3.1f + flock.stateTime, 1.0f) * 2.8f;
			bird.hop  = 0.35f;
			if (pick < 0.35f)
			{
				// a hop of a hand's width: it stays near its place
				const float side = bird.yaw + (pick - 0.17f) * 6.0f;
				glm::vec3 step = glm::vec3(std::sin(side), 0.0f, std::cos(side)) * 0.12f;
				if (glm::length(bird.position + step - bird.home) > 0.35f)
					step = -step;
				bird.position += step;
				bird.yaw = side;
			}
			else
				bird.yaw += (pick - 0.65f) * 2.0f;
		}
		bird.position.y = flock.isGround ? FloorAt(entityManager, bird.position.x, bird.position.z, bird.home.y)
		                                 : GroundAt(entityManager, bird.position.x, bird.position.z, bird.home.y);
	}
	if (flock.state == FlockComponent::State::Landing)
	{
		bool allDown = true;
		for (const FlockComponent::Bird& bird : flock.birds)
			allDown = allDown && bird.flight <= 0.0f && !bird.isHidden
				&& (!flock.isGround || glm::length(bird.position - bird.home) < 0.06f);
		if (allDown)
		{
			flock.state     = FlockComponent::State::Sitting;
			flock.stateTime = 0.0f;
		}
	}
}

}

void FlockSystem::PrepareForPlay(EntityManager& entityManager)
{
	for (FlockComponent& flock : entityManager.GetAllComponents<FlockComponent>())
	{
		const TransformComponent* transform = entityManager.GetComponent<TransformComponent>(entityManager.GetEntityIDForComponent(flock));
		SitDown(entityManager, flock, transform ? transform->position : glm::vec3(0.0f));
	}
	LastPlaces().clear();
}

void FlockSystem::Update(EntityManager& entityManager, float deltaTime)
{
	auto& all = entityManager.GetAllComponents<FlockComponent>();
	if (all.empty() || deltaTime <= 0.0f)
		return;
	for (FlockComponent& flock : all)
	{
		const TransformComponent* transform = entityManager.GetComponent<TransformComponent>(entityManager.GetEntityIDForComponent(flock));
		const glm::vec3 center = transform ? transform->position : glm::vec3(0.0f);
		if (!flock.isScattered)
			SitDown(entityManager, flock, center);
		UpdateFlock(entityManager, flock, center, deltaTime);
	}
	auto& lastPlaces = LastPlaces();
	for (CharacterActionsComponent& actions : entityManager.GetAllComponents<CharacterActionsComponent>())
	{
		const unsigned int id = entityManager.GetEntityIDForComponent(actions);
		if (const TransformComponent* body = entityManager.GetComponent<TransformComponent>(id))
			lastPlaces[id] = body->position;
	}
}

void FlockSystem::Draw(EntityManager& entityManager, const SceneData& sceneData, float seconds)
{
	auto& all = entityManager.GetAllComponents<FlockComponent>();
	if (all.empty())
		return;

	RendererDevice& rendererDevice = Renderer::GetDevice();
	if (!GetShader())
		GetShader() = rendererDevice.CreateShader(VirtualFileSystem::Resolve(ShaderPath));
	Shader& shader = *GetShader();

	glm::vec3 lightDirection = glm::normalize(glm::vec3(-0.3f, -1.0f, -0.2f));
	glm::vec3 ambient = glm::vec3(0.3f);
	glm::vec3 diffuse = glm::vec3(0.7f);
	if (!sceneData.directionalLights.empty())
	{
		lightDirection = sceneData.directionalLights.front().direction;
		ambient        = sceneData.directionalLights.front().color.ambientIntensity;
		diffuse        = sceneData.directionalLights.front().color.diffuseIntensity;
	}

	shader.Bind();
	shader.SetUniformMatrix4fv("viewProjection", sceneData.projectionMatrix * sceneData.viewMatrix);
	shader.TrySetUniform3f("lightDirection", lightDirection);
	shader.TrySetUniform3f("lightAmbient", ambient);
	shader.TrySetUniform3f("lightDiffuse", diffuse);
	shader.TrySetUniform3f("cameraPosition", sceneData.cameraPosition);
	shader.TrySetUniform3f("fogColor", sceneData.fogColor);
	shader.TrySetUniform1f("fogDensity", sceneData.fogDensity);
	shader.TrySetUniform1f("time", seconds);
	shader.TrySetUniform1i("diffuseMap", DiffuseSlot);

	static std::vector<Instance> instances;
	for (FlockComponent& flock : all)
	{
		if (flock.birds.empty() || flock.modelName.empty())
			continue;
		FlockDrawer* drawer = FindDrawer(flock.modelName);
		if (!drawer)
			continue;
		instances.clear();
		for (const FlockComponent::Bird& bird : flock.birds)
		{
			if (bird.isHidden)
				continue;
			// The body pitches up as it climbs, down in a peck
			float pitch = 0.0f;
			if (bird.flight > 0.0f)
				pitch = glm::clamp(bird.velocity.y / glm::max(flock.flySpeed, 0.1f), -0.6f, 0.8f) * 0.6f;
			else if (bird.hop > 0.0f)
				pitch = -std::sin(bird.hop / 0.35f * 3.14159265f) * 0.5f;
			instances.push_back({ glm::vec4(bird.position, flock.size), glm::vec4(bird.yaw, bird.flight, bird.phase, pitch) });
		}
		shader.TrySetUniform3f("tint", flock.tint);
		shader.TrySetUniform1f("wingRoot", flock.wingRoot);
		shader.TrySetUniformBool("hasDiffuseMap", drawer->diffuse != nullptr);
		if (drawer->diffuse)
			drawer->diffuse->Bind(DiffuseSlot);
		drawer->drawer->Draw(instances.data(), (unsigned int)instances.size());
	}
}

}
