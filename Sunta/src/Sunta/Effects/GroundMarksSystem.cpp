#include "Core/SuntaPreCompiled.h"
#include "GroundMarksSystem.h"

#include <algorithm>
#include <memory>
#include <random>
#include <vector>
#include <glm/glm.hpp>

#include "GroundMarksComponent.h"
#include "Core/VirtualFileSystem.h"
#include "ECS/Component.h"
#include "ECS/EntityManager.h"
#include "Gameplay/EntityName.h"
#include "Gameplay/TerrainSystem.h"
#include "Renderer/ElementBuffer.h"
#include "Renderer/InstancedDrawer.h"
#include "Renderer/Renderer.h"
#include "Renderer/RendererDevice.h"
#include "Renderer/Shader.h"
#include "Renderer/VertexBuffer.h"
#include "Renderer/VertexLayouts.h"
#include "Scene/SceneData.h"

namespace Sunta
{

namespace
{

constexpr const char* ShaderPath = "@engine/Shaders/GroundMarks.shader";
// The terrain is trusted for the height (and slope) of a mark only this close to the body's feet: on a floor above
// the terrain (a crypt, a bridge) the feet are the ground
constexpr float TerrainTrust = 0.6f;
// How far apart the terrain is sampled for its slope
constexpr float SlopeStep = 0.35f;

// Each mark drawn: its place and size, its yaw, seed, stretch and how much of it is left (fade), its ground's normal
// and whether it is a pool
struct Instance
{
	glm::vec4 placeAndSize;
	glm::vec4 yawSeedStretchFade;
	glm::vec4 normalAndPool;
};

std::unique_ptr<InstancedDrawer>& GetDrawer() { static std::unique_ptr<InstancedDrawer> drawer; return drawer; }
std::shared_ptr<Shader>& GetShader() { static std::shared_ptr<Shader> shader; return shader; }

std::mt19937& Random() { static std::mt19937 random(1234u); return random; }

float Unit()
{
	return std::uniform_real_distribution<float>(0.0f, 1.0f)(Random());
}

void Prepare()
{
	if (GetDrawer())
		return;
	RendererDevice& rendererDevice = Renderer::GetDevice();
	// A square on the ground, -1..1 along x (the throw) and z
	static const glm::vec3 corners[4] = { { -1.0f, 0.0f, -1.0f }, { 1.0f, 0.0f, -1.0f }, { 1.0f, 0.0f, 1.0f }, { -1.0f, 0.0f, 1.0f } };
	static const unsigned int indices[6] = { 0, 2, 1, 0, 3, 2 };
	BufferDescriptor vertexDescriptor;
	vertexDescriptor.data = corners;
	vertexDescriptor.size = (unsigned int)sizeof(corners);
	auto vertices = rendererDevice.CreateVertexBuffer(vertexDescriptor);
	vertices->SetLayout(VertexLayouts::GetPositionOnlyLayout());
	BufferDescriptor triangleDescriptor;
	triangleDescriptor.data = indices;
	triangleDescriptor.size = (unsigned int)sizeof(indices);
	auto triangles = rendererDevice.CreateElementBuffer(triangleDescriptor);
	const BufferLayout instanceLayout
	{
		{ ShaderDataType::Float4, "iPlaceSize", false, true },
		{ ShaderDataType::Float4, "iYawSeedStretchFade", false, true },
		{ ShaderDataType::Float4, "iNormalPool", false, true }
	};
	GetDrawer() = std::make_unique<InstancedDrawer>(vertices, triangles, instanceLayout);
	GetShader() = rendererDevice.CreateShader(VirtualFileSystem::Resolve(ShaderPath));
}

GroundMarksComponent* FindMarks(EntityManager& entityManager, const std::string& name)
{
	unsigned int entityID = 0;
	if (name.empty() || !TryFindEntityByName(entityManager, name, entityID))
		return nullptr;
	return entityManager.GetComponent<GroundMarksComponent>(entityID);
}

// The ground under a point: the terrain (and its slope) when it lies near the given height, else flat at it
void GroundAt(EntityManager& entityManager, float x, float z, float groundHeight, float& outHeight, glm::vec3& outNormal)
{
	outHeight = groundHeight;
	outNormal = glm::vec3(0.0f, 1.0f, 0.0f);
	float here = 0.0f;
	if (!TerrainSystem::TryGetHeight(entityManager, x, z, here) || std::abs(here - groundHeight) > TerrainTrust)
		return;
	outHeight = here;
	float east = here, north = here;
	TerrainSystem::TryGetHeight(entityManager, x + SlopeStep, z, east);
	TerrainSystem::TryGetHeight(entityManager, x, z + SlopeStep, north);
	outNormal = glm::normalize(glm::vec3(here - east, SlopeStep, here - north));
}

void Add(GroundMarksComponent& marks, const GroundMarksComponent::Mark& mark)
{
	const int most = glm::clamp(marks.maxMarks, 0, GroundMarksComponent::MostMarks);
	if (most == 0)
		return;
	if ((int)marks.marks.size() < most)
	{
		marks.marks.push_back(mark);
		return;
	}
	// Full: the oldest one goes
	marks.nextMark = marks.nextMark % most;
	int oldest = 0;
	for (int i = 1; i < (int)marks.marks.size(); ++i)
		if (marks.marks[i].age > marks.marks[oldest].age)
			oldest = i;
	marks.marks[oldest] = mark;
}

}

void GroundMarksSystem::PrepareForPlay(EntityManager& entityManager)
{
	for (GroundMarksComponent& marks : entityManager.GetAllComponents<GroundMarksComponent>())
	{
		marks.marks.clear();
		marks.nextMark = 0;
	}
}

void GroundMarksSystem::Update(EntityManager& entityManager, float deltaTime)
{
	for (GroundMarksComponent& marks : entityManager.GetAllComponents<GroundMarksComponent>())
	{
		for (GroundMarksComponent::Mark& mark : marks.marks)
			mark.age += deltaTime;
		const float lifetime = marks.lifetimeSeconds;
		marks.marks.erase(std::remove_if(marks.marks.begin(), marks.marks.end(),
			[lifetime](const GroundMarksComponent::Mark& mark) { return mark.age >= lifetime; }), marks.marks.end());
	}
}

bool GroundMarksSystem::Splash(EntityManager& entityManager, const std::string& marksName, const glm::vec3& point, float groundHeight,
	const glm::vec3& direction)
{
	GroundMarksComponent* marks = FindMarks(entityManager, marksName);
	if (!marks)
		return false;
	glm::vec3 along(direction.x, 0.0f, direction.z);
	if (glm::length(along) < 0.001f)
		along = glm::vec3(std::cos(Unit() * 6.2831853f), 0.0f, std::sin(Unit() * 6.2831853f));
	along = glm::normalize(along);
	// Thrown ahead of the body along the blow, a little aside
	const glm::vec3 side(-along.z, 0.0f, along.x);
	const glm::vec3 at = glm::vec3(point.x, groundHeight, point.z) + along * (marks->throwDistance * (0.35f + 0.65f * Unit()))
		+ side * ((Unit() - 0.5f) * 0.4f);

	GroundMarksComponent::Mark mark;
	GroundAt(entityManager, at.x, at.z, groundHeight, mark.position.y, mark.normal);
	mark.position.x = at.x;
	mark.position.z = at.z;
	mark.yaw     = std::atan2(along.z, along.x) + (Unit() - 0.5f) * 0.5f;
	mark.size    = marks->size * (1.0f + (Unit() * 2.0f - 1.0f) * marks->sizeRandomness);
	mark.stretch = marks->stretch * (0.8f + 0.4f * Unit());
	mark.seed    = Unit();
	Add(*marks, mark);
	return true;
}

bool GroundMarksSystem::Pool(EntityManager& entityManager, const std::string& marksName, const glm::vec3& point, float groundHeight)
{
	GroundMarksComponent* marks = FindMarks(entityManager, marksName);
	if (!marks || marks->poolSize <= 0.0f)
		return false;
	GroundMarksComponent::Mark mark;
	GroundAt(entityManager, point.x, point.z, groundHeight, mark.position.y, mark.normal);
	mark.position.x = point.x;
	mark.position.z = point.z;
	mark.yaw     = Unit() * 6.2831853f;
	mark.size    = marks->poolSize * (0.85f + 0.3f * Unit());
	mark.stretch = 1.0f + 0.35f * Unit();
	mark.seed    = Unit();
	mark.kind    = 1;
	Add(*marks, mark);
	return true;
}

bool GroundMarksSystem::Print(EntityManager& entityManager, const std::string& marksName, const glm::vec3& foot, float groundHeight,
	const glm::vec3& forward)
{
	GroundMarksComponent* marks = FindMarks(entityManager, marksName);
	if (!marks || marks->footprintSize <= 0.0f)
		return false;
	// Soft ground only: the terrain, near the feet (a floor, a bridge, a stair above it keeps no print)
	float terrain = 0.0f;
	if (!TerrainSystem::TryGetHeight(entityManager, foot.x, foot.z, terrain) || std::abs(terrain - groundHeight) > 0.25f)
		return false;
	glm::vec3 along(forward.x, 0.0f, forward.z);
	if (glm::length(along) < 0.001f)
		return false;
	along = glm::normalize(along);

	GroundMarksComponent::Mark mark;
	GroundAt(entityManager, foot.x, foot.z, groundHeight, mark.position.y, mark.normal);
	mark.position.x = foot.x;
	mark.position.z = foot.z;
	mark.yaw     = std::atan2(along.z, along.x) + (Unit() - 0.5f) * 0.15f;
	// (the square is 'size' across and 'stretch' times as long: a sole is about 2.6 times as long as it is wide, a
	// hoof a little longer than wide)
	const float stretch = marks->isHoof ? 1.15f : 2.6f;
	mark.size    = marks->footprintSize / stretch;
	mark.stretch = stretch;
	mark.seed    = Unit();
	mark.kind    = marks->isHoof ? 3 : 2;
	Add(*marks, mark);
	return true;
}

void GroundMarksSystem::Draw(EntityManager& entityManager, const SceneData& sceneData)
{
	auto& all = entityManager.GetAllComponents<GroundMarksComponent>();
	bool any = false;
	for (const GroundMarksComponent& marks : all)
		any = any || !marks.marks.empty();
	if (!any)
		return;

	Prepare();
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

	static std::vector<Instance> instances;
	for (const GroundMarksComponent& marks : all)
	{
		if (marks.marks.empty())
			continue;
		instances.clear();
		for (const GroundMarksComponent::Mark& mark : marks.marks)
		{
			const float grow = mark.kind == 1 ? marks.poolGrowSeconds : mark.kind == 2 ? 0.0f : marks.growSeconds;
			const float grown = grow > 0.0f ? glm::clamp(mark.age / grow, 0.0f, 1.0f) : 1.0f;
			// (eased: fast at first, slowing as it spreads)
			const float size = mark.size * 0.5f * (0.35f + 0.65f * (1.0f - (1.0f - grown) * (1.0f - grown)));
			const float left = marks.lifetimeSeconds - mark.age;
			const float fade = marks.fadeSeconds > 0.0f ? glm::clamp(left / marks.fadeSeconds, 0.0f, 1.0f) : 1.0f;
			instances.push_back({ glm::vec4(mark.position, size), glm::vec4(mark.yaw, mark.seed, mark.stretch, fade),
				glm::vec4(mark.normal, (float)mark.kind) });
		}
		shader.TrySetUniform3f("markColor", marks.color);
		shader.TrySetUniform3f("innerColor", marks.innerColor);
		GetDrawer()->Draw(instances.data(), (unsigned int)instances.size());
	}
}

}
