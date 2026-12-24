#include "Core/SuntaPreCompiled.h"
#include "InputBindings.h"

#include "Core/GameConfig.h"
#include "Core/InputManager.h"
#include "Core/Log.h"
#include "Core/VirtualFileSystem.h"

#include <algorithm>
#include <array>
#include <cctype>
#include <cstdlib>
#include <fstream>
#include <set>
#include <nlohmann/json.hpp>

namespace Sunta::InputBindings
{
namespace
{
	namespace fs = std::filesystem;
	using Json = nlohmann::json;
	Bindings defaults;
	Bindings current;
	bool explicitLayout = false;
	fs::path playerFile;
	std::array<int, MouseBase + 8> physical{};

	fs::path ProjectFile()
	{
		return VirtualFileSystem::Resolve("@game/InputBindings.json");
	}

	fs::path PlayerFile()
	{
		GameConfig config;
		if (!GameConfig::TryLoad(GameConfig::DefaultPath, config))
			return {};
		fs::path root;
#if defined(SUNTA_PLATFORM_WINDOWS)
		char* directory = nullptr;
		size_t length = 0;
		_dupenv_s(&directory, &length, "APPDATA");
		if (directory) root = directory;
		free(directory);
#elif defined(SUNTA_PLATFORM_MAC)
		if (const auto* home = std::getenv("HOME"))
			root = fs::path(home) / "Library" / "Application Support";
#else
		if (const auto* dir = std::getenv("XDG_CONFIG_HOME"); dir && *dir)
			root = dir;
		else if (const auto* home = std::getenv("HOME"))
			root = fs::path(home) / ".config";
#endif
		if (root.empty()) return {};
		// Encode separators and other unsafe bytes, including those in user-authored names.
		std::string folder = "Game-";
		constexpr char hex[] = "0123456789ABCDEF";
		for (unsigned char c : config.name)
		{
			if (std::isalnum(c) || c == '-' || c == '_') folder += c;
			else { folder += '%'; folder += hex[c >> 4]; folder += hex[c & 15]; }
		}
		return root / "SuntaEngine" / folder / "InputBindings.json";
	}

	bool Allowed(int code)
	{
		const auto& codes = Codes();
		return std::find(codes.begin(), codes.end(), code) != codes.end();
	}

	bool Valid(const Bindings& bindings)
	{
		std::set<int> actions, buttons;
		for (const auto& b : bindings)
			if (!Allowed(b.logical) || !Allowed(b.physical) || b.label.empty() || b.label.size() > 48 ||
				!actions.insert(b.logical).second || !buttons.insert(b.physical).second)
				return false;
		return !bindings.empty();
	}

	Bindings Read(const fs::path& path, const Bindings& fallback)
	{
		std::ifstream stream(path);
		if (!stream) return fallback;
		try
		{
			const auto data = Json::parse(stream);
			Bindings result;
			for (const auto& row : data.at("bindings"))
				result.push_back({ row.at("logical").get<int>(), row.at("physical").get<int>(), row.at("label").get<std::string>() });
			if (Valid(result)) return result;
		}
		catch (const Json::exception&) {}
		SUNTA_ENGINE_LOG_WARNING("Invalid input bindings, using defaults");
		return fallback;
	}

	bool Write(const fs::path& path, const Bindings& values)
	{
		if (path.empty() || !Valid(values)) return false;
		std::error_code error;
		fs::create_directories(path.parent_path(), error);
		if (error) return false;
		Json rows = Json::array();
		for (const auto& b : values)
			rows.push_back({ {"logical", b.logical}, {"physical", b.physical}, {"label", b.label} });
		auto temp = path;
		temp += ".tmp";
		std::ofstream out(temp, std::ios::trunc);
		out << Json{{"bindings", rows}}.dump(2) << '\n';
		out.close();
		if (!out) return false;
		fs::rename(temp, path, error);
		return !error;
	}

	void Activate(Bindings bindings)
	{
		current = std::move(bindings);
		for (int i = 0; i < static_cast<int>(physical.size()); ++i) physical[i] = i;
		// Older projects can use arbitrary key codes in Lua and cutscenes.
		// In an explicit layout removing an action deliberately disables it.
		if (explicitLayout)
			for (int code : Codes()) physical[code] = -1;
		else
			for (const auto& b : current) physical[b.physical] = -1;
		for (const auto& b : current) physical[b.logical] = b.physical;
	}

	int Resolve(int logical)
	{
		if (logical < 0 || logical >= static_cast<int>(physical.size())) return -1;
		return current.empty() ? logical : physical[logical];
	}
}

const std::vector<int>& Codes()
{
	static const auto codes = [] {
		std::vector<int> result;
		for (int i = 'A'; i <= 'Z'; ++i) result.push_back(i);
		for (int i = '0'; i <= '9'; ++i) result.push_back(i);
		for (int i : {GLFW_KEY_SPACE, GLFW_KEY_LEFT_SHIFT, GLFW_KEY_RIGHT_SHIFT, GLFW_KEY_LEFT_CONTROL,
			GLFW_KEY_RIGHT_CONTROL, GLFW_KEY_LEFT_ALT, GLFW_KEY_RIGHT_ALT, GLFW_KEY_UP, GLFW_KEY_DOWN, GLFW_KEY_LEFT, GLFW_KEY_RIGHT, GLFW_KEY_COMMA,
			GLFW_KEY_PERIOD, GLFW_KEY_SLASH, GLFW_KEY_MINUS, GLFW_KEY_EQUAL, GLFW_KEY_SEMICOLON,
			GLFW_KEY_LEFT_BRACKET, GLFW_KEY_RIGHT_BRACKET}) result.push_back(i);
		for (int i = 0; i < 8; ++i) result.push_back(MouseBase + i);
		return result;
	}();
	return codes;
}

std::string Name(int code)
{
	switch (code)
	{
	case GLFW_KEY_SPACE: return "Space";
	case GLFW_KEY_LEFT_SHIFT: return "Left Shift";
	case GLFW_KEY_RIGHT_SHIFT: return "Right Shift";
	case GLFW_KEY_LEFT_CONTROL: return "Left Ctrl";
	case GLFW_KEY_RIGHT_CONTROL: return "Right Ctrl";
	case GLFW_KEY_LEFT_ALT: return "Left Alt";
	case GLFW_KEY_RIGHT_ALT: return "Right Alt";
	case GLFW_KEY_UP: return "Up";
	case GLFW_KEY_DOWN: return "Down";
	case GLFW_KEY_LEFT: return "Left";
	case GLFW_KEY_RIGHT: return "Right";
	case MouseBase: return "LMB";
	case MouseBase + 1: return "RMB";
	case MouseBase + 2: return "MMB";
	default:
		if (code >= MouseBase && code < MouseBase + 8) return "Mouse " + std::to_string(code - MouseBase + 1);
		return code > 32 && code < 127 ? std::string(1, static_cast<char>(code)) : "Unbound";
	}
}

Bindings EngineDefaults()
{
	return {
		{'W','W',"Move forward"}, {'S','S',"Move backward"}, {'A','A',"Move left"}, {'D','D',"Move right"},
		{GLFW_KEY_LEFT_SHIFT, GLFW_KEY_LEFT_SHIFT, "Run / dodge"}, {GLFW_KEY_SPACE, GLFW_KEY_SPACE, "Jump / confirm"},
		{'E','E',"Interact / skip"}, {'Q','Q',"Lock on"}, {MouseBase, MouseBase,"Attack"},
		{MouseBase + 1, MouseBase + 1,"Guard"}, {GLFW_KEY_LEFT_CONTROL, GLFW_KEY_LEFT_CONTROL, "Heavy modifier / crouch"},
		{'F','F',"Parry"}, {'R','R',"Heal"}, {'I','I',"Inventory"}, {'X','X',"Stop narration"},
		{'G','G',"Summon"}, {'C','C',"Tether"}, {'T','T',"Weapon form"}, {'Z','Z',"Skill"}, {'V','V',"Wrath"},
		{'1','1',"Ability 1"}, {'2','2',"Ability 2"}, {'3','3',"Ability 3"}, {'4','4',"Ability 4"}
	};
}

Bindings ProjectDefaults() { return Read(ProjectFile(), EngineDefaults()); }
bool SaveProject(const Bindings& bindings) { return Write(ProjectFile(), bindings); }

bool Assign(Bindings& bindings, int logical, int code)
{
	if (!Allowed(code)) return false;
	auto row = std::find_if(bindings.begin(), bindings.end(), [logical](const Binding& b) { return b.logical == logical; });
	if (row == bindings.end()) return false;
	for (auto& b : bindings)
		if (b.physical == code) { std::swap(b.physical, row->physical); return true; }
	row->physical = code;
	return true;
}

void Load()
{
	defaults = Read(ProjectFile(), {});
	explicitLayout = !defaults.empty();
	if (!explicitLayout) defaults = EngineDefaults();
	playerFile = PlayerFile();
	auto settings = defaults;
	// Ignore overrides for removed actions and retain the author's labels and ordering.
	for (const auto& saved : Read(playerFile, {}))
		Assign(settings, saved.logical, saved.physical);
	Activate(std::move(settings));
}

const Bindings& List() { return current; }

int Capture()
{
	for (int code : Codes())
		if (code >= MouseBase ? InputManager::IsMouseButtonDown(code - MouseBase) : InputManager::IsNewPress(code))
			return code;
	return -1;
}

bool Rebind(int logical, int code)
{
	auto next = current;
	if (!Assign(next, logical, code)) return false;
	Bindings overrides;
	for (size_t i = 0; i < next.size(); ++i)
		if (next[i].physical != defaults[i].physical) overrides.push_back(next[i]);
	if (overrides.empty()) return Reset();
	if (!Write(playerFile, overrides)) return false;
	Activate(std::move(next));
	return true;
}

bool Reset()
{
	std::error_code error;
	if (!playerFile.empty()) fs::remove(playerFile, error);
	if (error) return false;
	Activate(defaults);
	return true;
}

bool IsKeyPressed(int logical)
{
	const int code = Resolve(logical);
	return code >= MouseBase ? InputManager::IsMouseButtonPressed(code - MouseBase) : code >= 0 && InputManager::IsKeyPressed(code);
}

bool IsKeyDown(int logical)
{
	const int code = Resolve(logical);
	return code >= MouseBase ? InputManager::IsMouseButtonDown(code - MouseBase) : code >= 0 && InputManager::IsKeyDown(code);
}

// Inventory and level-up screens accept arrow shortcuts unless a binding already uses that key.
bool IsUnassignedKeyDown(int physicalKey)
{
	return InputManager::IsKeyDown(physicalKey) &&
		std::none_of(current.begin(), current.end(), [physicalKey](const Binding& b) { return b.physical == physicalKey; });
}

bool IsMouseButtonPressed(int button) { return button >= 0 && button < 8 && IsKeyPressed(MouseBase + button); }
bool IsMouseButtonDown(int button) { return button >= 0 && button < 8 && IsKeyDown(MouseBase + button); }

// Match whole key names in the supplied controls guides. Walk the source once:
// swapping W and S must not substitute a replacement a second time.
std::string Describe(const std::string& text)
{
	static const std::pair<const char*, int> aliases[] = {
		{"Left mouse (LMB)", MouseBase}, {"Left click", MouseBase}, {"left click", MouseBase},
		{"left-click", MouseBase}, {"right mouse", MouseBase + 1}, {"LMB", MouseBase}, {"RMB", MouseBase + 1},
		{"Left Ctrl", GLFW_KEY_LEFT_CONTROL}, {"Ctrl", GLFW_KEY_LEFT_CONTROL},
		{"Left Shift", GLFW_KEY_LEFT_SHIFT}, {"Shift", GLFW_KEY_LEFT_SHIFT},
		{"Space", GLFW_KEY_SPACE}, {"SPACE", GLFW_KEY_SPACE}
	};
	auto word = [&](size_t i) { return i < text.size() && std::isalnum(static_cast<unsigned char>(text[i])); };
	std::string result;
	for (size_t i = 0; i < text.size();)
	{
		int logical = -1;
		size_t length = 1;
		if (i == 0 || !word(i - 1))
		{
			for (const auto& [token, code] : aliases)
			{
				const size_t n = std::char_traits<char>::length(token);
				if (!text.compare(i, n, token) && !word(i + n))
				{
					logical = code;
					length = n;
					break;
				}
			}
			if (logical < 0 && !word(i + 1))
			{
				const char c = text[i];
				if (c >= 'A' && c <= 'Z') logical = c;
				if (c >= '0' && c <= '9' && (i == 0 || text[i - 1] == '[' || (i == 4 && text.compare(0, 4, "Tap ") == 0))
					&& (i + 1 == text.size() || text[i + 1] != '.')) logical = c;
			}
		}
		if (logical >= 0 && Resolve(logical) >= 0 && Resolve(logical) != logical)
			result += Name(Resolve(logical));
		else
			result.append(text, i, length);
		i += length;
	}
	return result;
}
}
