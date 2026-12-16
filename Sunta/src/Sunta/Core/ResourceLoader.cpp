#include "SuntaPreCompiled.h"
#include "ResourceLoader.h"

#include "ResourceManager.h"
#include "Renderer/Primitives.h"
#include "Renderer/Mesh.h"
#include "Renderer/Material.h"
#include "EngineAssets.h"
#include "Renderer/Shader.h"
#include "VirtualFileSystem.h"
#include "Utilities/TextureNamingConventionsUtilities.h"
#include "Utilities/FileSystemUtilities.h"
#include "Renderer/Renderer.h"
#include "LoadingScreen.h"
#include "Log.h"

namespace Sunta
{

namespace
{

// Where the loading screen's bar is after each part (the models are most of the wait, see LoadModelsFromDirectory)
constexpr float ModelsStartAt = 0.15f;
constexpr float ModelsEndAt   = 0.9f;

// The engine's own models loaded by name in LoadModels
constexpr int EngineModelCount = 10;

int modelsToLoad = 0;
int modelsLoaded = 0;

void ReportModel(const std::string& name)
{
	++modelsLoaded;
	const float part = modelsToLoad > 0 ? (float)modelsLoaded / (float)modelsToLoad : 1.0f;
	LoadingScreen::Step(ModelsStartAt + (ModelsEndAt - ModelsStartAt) * part, "Loading " + name);
}

}

void ResourceLoader::Init()
{
	LoadingScreen::Step(0.02f, "Loading shaders");
	LoadShaders();
	LoadingScreen::Step(0.05f, "Loading textures");
	LoadTextures();
	LoadingScreen::Step(0.09f, "Loading materials");
	LoadMaterials();
	LoadMeshes();
	LoadTexturesNamingConvention();
	LoadingScreen::Step(ModelsStartAt, "Loading models");
	LoadModels();
	LoadingScreen::Step(ModelsEndAt, "Models loaded");
}

void ResourceLoader::InitEditorAssets()
{
	LoadIcons();
	LoadUIAssets();
}

void ResourceLoader::LoadShaders()
{
	using namespace Sunta::EngineAssets;
	ResourceManager::LoadShader(Shaders::Lit,		"@engine/Shaders/Lit.shader");
	ResourceManager::LoadShader(Shaders::Unlit,		"@engine/Shaders/Unlit.shader");
	ResourceManager::LoadShader(Shaders::Error,		"@engine/Shaders/Error.shader");

	// The game's own shaders (any .shader file under its "res", e.g. res/Shaders): a material picks one by its file name
	LoadShadersFromDirectory(VirtualFileSystem::Resolve("@game"));
}

// Every .shader of a game is registered by its file name without the extension ("Res/Shaders/Toon.shader" is "Toon").
// What the renderer gives it is read from what it declares: 'bones[' gets the skinning matrices of animated models,
// 'directionalLights' gets the lights of the scene (as the engine's Lit shader); any other uniform is set by its
// material. A name the engine already uses (Lit, Unlit, Error) is left out, with a warning
void ResourceLoader::LoadShadersFromDirectory(const std::filesystem::path& directoryPath)
{
	using namespace Sunta::EngineAssets;
	if (!std::filesystem::exists(directoryPath))
		return;

	for (const auto& entry : std::filesystem::recursive_directory_iterator(directoryPath))
	{
		if (!entry.is_regular_file() || entry.path().extension() != ".shader")
			continue;
		const std::string name = entry.path().stem().string();
		if (name == Shaders::Lit || name == Shaders::Unlit || name == Shaders::Error)
		{
			SUNTA_ENGINE_LOG_WARNING("ResourceLoader: the game's shader '{0}' has the name of an engine shader, it is not loaded (rename it)",
				entry.path().string());
			continue;
		}
		ResourceManager::LoadShader(name, entry.path().string());
		std::shared_ptr<Shader> shader = ResourceManager::GetShaderData(name);
		if (!shader)
			continue;
		std::ifstream file(entry.path());
		const std::string source((std::istreambuf_iterator<char>(file)), std::istreambuf_iterator<char>());
		if (source.find("bones[") != std::string::npos)
			shader->AddFeature(ShaderFeature::Skinning);
		if (source.find("directionalLights") != std::string::npos)
			shader->AddFeature(ShaderFeature::Lighting);
	}
}

void ResourceLoader::LoadTextures()
{
	using namespace Sunta::EngineAssets;

	ResourceManager::LoadTexture(Textures::Container2Diffuse,	"@engine/Textures/container2.png");
	ResourceManager::LoadTexture(Textures::Container2Specular,	"@engine/Textures/container2_specular.png");
	ResourceManager::LoadTexture(Textures::WhiteTexture,		"@engine/Textures/whitePixel.png");
	ResourceManager::LoadTexture(Textures::ErrorTexture,		"@engine/Textures/errorTexture.png");

	ResourceManager::LoadTexture(Textures::CubeContainer,		"@engine/Textures/container.jpg");
	ResourceManager::LoadTexture(Textures::CubeChad,			"@engine/Textures/chad.png");
}

void ResourceLoader::LoadMaterials()
{
	using namespace Sunta::EngineAssets;

	// Error Material
	auto errorShader = ResourceManager::GetShaderData(Shaders::Error);
	auto errorMaterial = std::make_shared<Material>(errorShader);
	errorMaterial->SetUniform3f("errorColor", glm::vec3(1.0f, 0.0f, 1.0f));
	ResourceManager::LoadMaterial(Materials::Error, errorMaterial);

	// Default Material (Lit)
	auto litShader = ResourceManager::GetShaderData(Shaders::Lit);
	litShader->AddFeature(ShaderFeature::Lighting);
	litShader->AddFeature(ShaderFeature::Skinning);
	auto defaultMaterial = std::make_shared<Material>(litShader);
	defaultMaterial->SetAmbient(glm::vec3(0.25f, 0.2f, 0.05f))
		.SetDiffuse(glm::vec3(0.75f, 0.6f, 0.24f))
		.SetSpecular(glm::vec3(0.63f, 0.56f, 0.37f))
		.SetShininess(128.0f);
	ResourceManager::LoadMaterial(Materials::Default, defaultMaterial);

	// Unlit Material
	auto unlitShader = ResourceManager::GetShaderData(Shaders::Unlit);
	auto unlitMaterial = std::make_shared<Material>(unlitShader);
	ResourceManager::LoadMaterial(Materials::Unlit, unlitMaterial);

	// Textures Material
	auto texturedMaterial = std::make_shared<Material>(
		litShader,
		ResourceManager::GetTextureData(Textures::Container2Diffuse),
		ResourceManager::GetTextureData(Textures::Container2Specular)
	);
	texturedMaterial->SetAmbient(glm::vec3(1.0f))
		.SetDiffuse(glm::vec3(1.0f))
		.SetSpecular(glm::vec3(1.0f))
		.SetShininess(32.0f);
	ResourceManager::LoadMaterial(Materials::Textured, texturedMaterial);

	LoadMaterialsFromDirectory(VirtualFileSystem::Resolve("@engine"));
	LoadMaterialsFromDirectory(VirtualFileSystem::Resolve("@game"));
}

void ResourceLoader::LoadMeshes()
{
	using namespace Sunta::EngineAssets;

	auto& rendererDevice = Renderer::GetDevice();

	ResourceManager::LoadMesh(Meshes::Cube,     [&]() { return Primitives::CreateCube(rendererDevice); });
	ResourceManager::LoadMesh(Meshes::Pyramid,  [&]() { return Primitives::CreatePyramide(rendererDevice); });
	ResourceManager::LoadMesh(Meshes::Sphere,   [&]() { return Primitives::CreateSphere(rendererDevice); });
	ResourceManager::LoadMesh(Meshes::Capsule,  [&]() { return Primitives::CreateCapsule(rendererDevice); });
	ResourceManager::LoadMesh(Meshes::Cone,     [&]() { return Primitives::CreateCone(rendererDevice); });
}

void ResourceLoader::LoadTexturesNamingConvention()
{
	TextureNamingConventionsUtilities::LoadFromFile(VirtualFileSystem::Resolve("@engine/Textures/texture_naming.textureconfig"));
}

void ResourceLoader::LoadModels()
{
	using namespace Sunta::EngineAssets;


	// How many there are to load, for the loading screen's bar
	modelsToLoad = EngineModelCount;
	modelsLoaded = 0;
	const std::filesystem::path gameFolder = VirtualFileSystem::Resolve("@game");
	if (std::filesystem::exists(gameFolder))
	{
		for (const auto& entry : std::filesystem::recursive_directory_iterator(gameFolder))
		{
			std::string extension = entry.path().extension().string();
			std::transform(extension.begin(), extension.end(), extension.begin(), ::tolower);
			if (entry.is_regular_file() && IsModelExtension(extension))
				++modelsToLoad;
		}
	}

	ResourceManager::LoadModel(Models::Backpack, "@engine/Models/backpack/backpack.obj", 0.5f);
	ReportModel("Backpack");
	ResourceManager::LoadModel(Models::Knight,      "@engine/Models/Knight/knight.gltf");
	ReportModel("Knight");
	ResourceManager::LoadModel(Models::KnightSword, "@engine/Models/KnightSword/knight_sword.gltf");
	ReportModel("KnightSword");
	ResourceManager::LoadModel(Models::KnightShield, "@engine/Models/KnightShield/knight_shield.gltf");
	ReportModel("KnightShield");
	ResourceManager::LoadModel(Models::FogGate, "@engine/Models/FogGate/fog_gate.gltf");
	ReportModel("FogGate");
	ResourceManager::LoadModel(Models::Boss, "@engine/Models/Boss/boss.gltf");
	ReportModel("Boss");
	ResourceManager::LoadModel(Models::BossAxe, "@engine/Models/BossAxe/boss_axe.gltf");
	ReportModel("BossAxe");
	ResourceManager::LoadModel(Models::RustedKnight, "@engine/Models/RustedKnight/rusted_knight.gltf");
	ReportModel("RustedKnight");
	ResourceManager::LoadModel(Models::Bonfire,      "@engine/Models/Bonfire/bonfire.gltf");
	ReportModel("Bonfire");

	// Models added by the user to the game's folder. Scenes refer to them by name
	LoadModelsFromDirectory(VirtualFileSystem::Resolve("@game"));
}

void ResourceLoader::LoadIcons()
{
	using namespace Sunta::EngineAssets;

	ResourceManager::LoadEditorIcon(Icons::DefaultFolder,       "@engine/Textures/Icons/default_folder_icon.png");
	ResourceManager::LoadEditorIcon(Icons::CppFolder,           "@engine/Textures/Icons/cpp_folder_icon.png");
	ResourceManager::LoadEditorIcon(Icons::LuaFolder,           "@engine/Textures/Icons/lua_scripts_folder_icon.png");
	ResourceManager::LoadEditorIcon(Icons::ModelFolder,         "@engine/Textures/Icons/3d_model_folder_icon.png");
	ResourceManager::LoadEditorIcon(Icons::ShaderFolder,        "@engine/Textures/Icons/shader_folder_icon.png");
	ResourceManager::LoadEditorIcon(Icons::ImageFolder,         "@engine/Textures/Icons/image_folder_icon.png");
	ResourceManager::LoadEditorIcon(Icons::AudioFolder,         "@engine/Textures/Icons/audio_folder_icon.png");
	ResourceManager::LoadEditorIcon(Icons::FontsFolder,         "@engine/Textures/Icons/fonts_folder_icon.png");
	ResourceManager::LoadEditorIcon(Icons::MaterialFolder,      "@engine/Textures/Icons/material_folder_icon.png");
	ResourceManager::LoadEditorIcon(Icons::SceneFolder,			"@engine/Textures/Icons/scene_folder_icon.png");
	ResourceManager::LoadEditorIcon(Icons::SkyboxFolder,        "@engine/Textures/Icons/skybox_folder_icon.png");
	ResourceManager::LoadEditorIcon(Icons::VideoFolder,         "@engine/Textures/Icons/video_folder_icon.png");
	ResourceManager::LoadEditorIcon(Icons::UIFolder,            "@engine/Textures/Icons/ui_folder_icon.png");
	ResourceManager::LoadEditorIcon(Icons::AppFolder,           "@engine/Textures/Icons/app_folder_icon.png");
	ResourceManager::LoadEditorIcon(Icons::AnimationFolder,     "@engine/Textures/Icons/animation_folder_icon.png");
	ResourceManager::LoadEditorIcon(Icons::EffectsFolder,       "@engine/Textures/Icons/effects_folder_icon.png");
	ResourceManager::LoadEditorIcon(Icons::CharacterFolder,     "@engine/Textures/Icons/character_folder_icon.png");
	ResourceManager::LoadEditorIcon(Icons::PropsFolder,         "@engine/Textures/Icons/props_folder_icon.png");

	ResourceManager::LoadEditorIcon(Icons::DefaultFile,         "@engine/Textures/Icons/default_file_icon.png");
	ResourceManager::LoadEditorIcon(Icons::CppFile,             "@engine/Textures/Icons/cpp_file_icon.png");
	ResourceManager::LoadEditorIcon(Icons::LuaFile,             "@engine/Textures/Icons/lua_file_icon.png");
	ResourceManager::LoadEditorIcon(Icons::ModelFile,           "@engine/Textures/Icons/3d_model_file_icon.png");
	ResourceManager::LoadEditorIcon(Icons::ShaderFile,          "@engine/Textures/Icons/shader_file_icon.png");
	ResourceManager::LoadEditorIcon(Icons::ImageFile,           "@engine/Textures/Icons/image_file_icon.png");
	ResourceManager::LoadEditorIcon(Icons::AudioFile,           "@engine/Textures/Icons/audio_file_icon.png");
	ResourceManager::LoadEditorIcon(Icons::FontFile,            "@engine/Textures/Icons/font_file_icon.png");
	ResourceManager::LoadEditorIcon(Icons::MaterialFile,        "@engine/Textures/Icons/material_file_icon.png");
	ResourceManager::LoadEditorIcon(Icons::SceneFile,			"@engine/Textures/Icons/scene_file_icon.png");
	ResourceManager::LoadEditorIcon(Icons::VideoFile,           "@engine/Textures/Icons/video_file_icon.png");

	ResourceManager::LoadEditorIcon(Icons::Cube,                "@engine/Textures/Icons/cube_icon.png");
	ResourceManager::LoadEditorIcon(Icons::Capsule,             "@engine/Textures/Icons/capsule_icon.png");
	ResourceManager::LoadEditorIcon(Icons::Sphere,              "@engine/Textures/Icons/sphere_icon.png");
	ResourceManager::LoadEditorIcon(Icons::Cone,                "@engine/Textures/Icons/cone_icon.png");
	ResourceManager::LoadEditorIcon(Icons::Pyramid,             "@engine/Textures/Icons/pyramid_icon.png");

	ResourceManager::LoadEditorIcon(Icons::BoxCollider,         "@engine/Textures/Icons/box_collider_icon.png");
	ResourceManager::LoadEditorIcon(Icons::CapsuleCollider,     "@engine/Textures/Icons/capsule_collider_icon.png");
	ResourceManager::LoadEditorIcon(Icons::SphereCollider,      "@engine/Textures/Icons/sphere_collider_icon.png");
															    
	ResourceManager::LoadEditorIcon(Icons::DirectionalLight,    "@engine/Textures/Icons/directional_light_icon.png");
	ResourceManager::LoadEditorIcon(Icons::PointLight,          "@engine/Textures/Icons/point_light_icon.png");
	ResourceManager::LoadEditorIcon(Icons::Spotlight,           "@engine/Textures/Icons/spotlight_icon.png");

	ResourceManager::LoadEditorIcon(Icons::Locked,				"@engine/Textures/Icons/locked_icon.png");
	ResourceManager::LoadEditorIcon(Icons::Unlocked,            "@engine/Textures/Icons/unlocked_icon.png");
	ResourceManager::LoadEditorIcon(Icons::MoveTool,            "@engine/Textures/Icons/move_tool_icon.png");
	ResourceManager::LoadEditorIcon(Icons::RotateTool,          "@engine/Textures/Icons/rotate_tool_icon.png");
	ResourceManager::LoadEditorIcon(Icons::ScaleTool,           "@engine/Textures/Icons/scale_tool_icon.png");
	ResourceManager::LoadEditorIcon(Icons::SnapOption,          "@engine/Textures/Icons/snap_option_icon.png");
														        
	ResourceManager::LoadEditorIcon(Icons::PlayButton,          "@engine/Textures/Icons/play_button_icon.png");
	ResourceManager::LoadEditorIcon(Icons::PauseButton,         "@engine/Textures/Icons/pause_button_icon.png");
	ResourceManager::LoadEditorIcon(Icons::StopButton,          "@engine/Textures/Icons/stop_button_icon.png");
	ResourceManager::LoadEditorIcon(Icons::RewindButton,        "@engine/Textures/Icons/rewind_button_icon.png");
	ResourceManager::LoadEditorIcon(Icons::LoopButton,          "@engine/Textures/Icons/loop_button_icon.png");

	ResourceManager::LoadEditorIcon(Icons::AnimationClip,       "@engine/Textures/Icons/animation_clip_icon.png");
	ResourceManager::LoadEditorIcon(Icons::AnimationController, "@engine/Textures/Icons/animation_controller_icon.png");
	ResourceManager::LoadEditorIcon(Icons::Pose,                "@engine/Textures/Icons/pose_icon.png");
	ResourceManager::LoadEditorIcon(Icons::Skeleton,            "@engine/Textures/Icons/skeleton_icon.png");
	ResourceManager::LoadEditorIcon(Icons::SoulsPlayer,         "@engine/Textures/Icons/souls_player_icon.png");
	ResourceManager::LoadEditorIcon(Icons::RustedKnight,        "@engine/Textures/Icons/rusted_knight_icon.png");
	ResourceManager::LoadEditorIcon(Icons::SoulsBonfire,        "@engine/Textures/Icons/souls_bonfire_icon.png");

	ResourceManager::LoadEditorIcon(Icons::BlendTree,           "@engine/Textures/Icons/blend_tree_icon.png");
	ResourceManager::LoadEditorIcon(Icons::Particle,            "@engine/Textures/Icons/particle_icon.png");
	ResourceManager::LoadEditorIcon(Icons::Physics,             "@engine/Textures/Icons/physics_icon.png");
	ResourceManager::LoadEditorIcon(Icons::PostProcessing,      "@engine/Textures/Icons/post_processing_icon.png");
	ResourceManager::LoadEditorIcon(Icons::Skybox,              "@engine/Textures/Icons/skybox_icon.png");
	ResourceManager::LoadEditorIcon(Icons::Transform,           "@engine/Textures/Icons/transform_icon.png");
	ResourceManager::LoadEditorIcon(Icons::Console,             "@engine/Textures/Icons/console_icon.png");

	ResourceManager::LoadEditorIcon(Icons::Bonfire,             "@engine/Textures/Icons/bonfire_icon.png");
	ResourceManager::LoadEditorIcon(Icons::CharacterTarget,     "@engine/Textures/Icons/character_target_icon.png");
	ResourceManager::LoadEditorIcon(Icons::Fog,                 "@engine/Textures/Icons/fog_icon.png");
	ResourceManager::LoadEditorIcon(Icons::StateMachine,        "@engine/Textures/Icons/state_machine_icon.png");
}

void ResourceLoader::LoadUIAssets()
{
	using namespace Sunta::EngineAssets;

	ResourceManager::LoadEditorIcon(UIAssets::EditorWindowBG,   "@engine/Textures/ui/editor_window_background.jpg");
	ResourceManager::LoadEditorIcon(UIAssets::FileBrowserBG ,   "@engine/Textures/ui/file_browser_background.jpg");
}

void ResourceLoader::LoadModelsFromDirectory(const std::filesystem::path& directoryPath)
{
	if (!std::filesystem::exists(directoryPath))
		return;

	for (const auto& entry : std::filesystem::recursive_directory_iterator(directoryPath))
	{
		if (!entry.is_regular_file())
			continue;

		std::string extension = entry.path().extension().string();
		std::transform(extension.begin(), extension.end(), extension.begin(), ::tolower);

		if (!IsModelExtension(extension))
			continue;

		// Same name the editor gives a model dropped into the scene (file name without extension)
		const std::string modelName = entry.path().stem().string();

		if (ResourceManager::HasModel(modelName))
			continue;

		ResourceManager::LoadModel(modelName, entry.path().string());
		ReportModel(modelName);
	}
}

void ResourceLoader::LoadMaterialsFromDirectory(const std::filesystem::path& directoryPath)
{
	if (!std::filesystem::exists(directoryPath))
		return;

	for (const auto& entry : std::filesystem::recursive_directory_iterator(directoryPath))
	{
		if (entry.is_regular_file() && entry.path().extension() == ".material")
		{
			ResourceManager::LoadMaterialFromFile(entry.path().string());
		}
	}

}

}