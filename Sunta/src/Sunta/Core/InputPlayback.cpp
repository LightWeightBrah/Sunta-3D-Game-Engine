// Every command of a test input script (SUNTA_INPUT_SCRIPT), in one place. One command per line:
// "<seconds> <command> <arguments>", '#' starts a comment. Times count from the first frame, in game time: they follow
// SUNTA_FIXED_DT and "timescale" (a script slowed down to 0.25 needs four times as many frames for one of its seconds).
//
// Played here (InputPlayback):
//   down KEY / up KEY                press / release (KEY: W, Space, Shift, Ctrl, Enter, Esc, Tab, Up/Down/Left/Right,
//                                    F1..F12, 0..9, A..Z, Mouse1/Mouse2/Mouse3)
//   tap KEY                          press now, release next frame
//   hold KEY SECONDS                 press now, release SECONDS later (default 0.5)
//   look DX DY [SECONDS]             move the mouse by DX, DY pixels (spread over SECONDS)
//   cursor X Y [SECONDS]             the editor GUI's pointer, window pixels from the top left (glides over SECONDS);
//                                    the pointer is drawn on the frames, so a recording shows where it clicks
//   wheel STEPS                      turns the editor GUI's mouse wheel (negative: down, scrolls a panel down)
//   view X Y Z PITCH YAW             the editor's free camera jumps there, turned PITCH degrees up and YAW around
//                                    (-90 looks along -Z): a recording of the editor starts from a chosen view
//   type TEXT                        types the rest of the line into the editor GUI's focused field, a letter every
//                                    0.04 s (keys like Enter, Tab, Backspace, Delete, Ctrl reach the GUI as taps)
//   every STEP UNTIL COMMAND ARGS    repeat COMMAND every STEP seconds from the line's time until UNTIL
//   shot NAME                        save the frame as NAME.png in SUNTA_TEST_OUT (a repeated name gets _000, _001...)
//   burst NAME SECONDS               save every frame for SECONDS: NAME_000.png, NAME_001.png... (with SUNTA_FIXED_DT
//                                    and "timescale" a smooth slow-motion sequence of a blow)
//   log TEXT                         write TEXT to the engine log
//   fps [LABEL]                      log the frames since the last fps: average FPS and the slowest frame (ms)
//   quit                             close the game (once every picture is written)
//   record on / record off           with SUNTA_RECORD_VIDEO=path.mp4 every frame goes into that video (through ffmpeg:
//                                    SUNTA_FFMPEG, else 'ffmpeg') and its sound into path.wav - on from the start;
//                                    off skips frames (loading, waiting) in both
//
// Played by the gameplay test bot (Gameplay/TestBot.cpp). NAME is an entity's Tag, '_' for a space ("Hollow_Knight"):
//   lockon [NAME] / unlock           keep the player locked on to the nearest enemy (NAME first, while it lives) /
//                                    drop the lock
//   approach DIST SECONDS            walk to the locked enemy until DIST meters from it, for SECONDS
//   fight SECONDS [DIST] [free]      stay DIST (1.1) meters from the enemy and attack whenever it is in reach
//                                    ("free": no lock, no walking - only the attacks; "stay": locked on, no walking)
//   deflect SECONDS                  raise the block just before every enemy blow that is coming
//   teleport X Y Z                   put the player there (on a terrain, on its ground)
//   where                            write the player's place, target and camera to the combat log
//   freeze / unfreeze                every enemy dormant (hidden, thinks nothing) / awake again
//   place NAME DX DZ [YAWDEG]        move NAME to the player + DX meters to the player's right and DZ ahead of
//                                    the player, facing the player (or turned to the world yaw YAWDEG); wakes it
//   enemyattack NAME ACTION [HOLD]   make the enemy NAME do ACTION now (light, heavy, leap, roll, backstep, parry,
//                                    block, jump: as the Lua enemy:attack); asked every frame until it starts, or
//                                    for HOLD seconds (a block lasts only while asked)
//   calm NAME|all [off]              the enemy stays awake (watches, circles, blocks) but never attacks on its own;
//                                    its health is kept full (a sparring dummy)
//   timescale S                      the whole game (and the script's time) runs S times as fast (0.01..10)
//   state on / state off             one "frame" row per frame per character near the player in combat_log.csv
//                                    (position, yaw, action, enemy state, clip, clip time, cross-fade, Hips bone)
//   camera side DIST [HEIGHT]        a review camera DIST meters to the side of the player and its target (locked
//                                    one, or the nearest enemy within 6 m), at HEIGHT (1.2) m; the side is chosen
//                                    when the command runs, the camera follows the middle of the two
//   camera X Y Z TX TY TZ            a camera standing at X Y Z looking at TX TY TZ
//   camera fly SECONDS X Y Z TX TY TZ  glides from where the review camera stands to X Y Z, looking at TX TY TZ
//   camera orbit SECONDS DEG0 DEG1 DIST0 [DIST1] [H0] [H1] [LOOK]  goes around the player (the middle between it and its
//                                    locked target) from DEG0 to DEG1 (0: behind it, 180: its face), its distance and
//                                    height changing on the way; it follows a moving player
//                                    and looks LOOK (1) m above its feet
//   hud off / hud on                 the HUD hidden (for a film) / shown again
//   camera off                       the follow camera again (a cutscene's camera always wins)
//   walkto X Z [run]                 the camera turns to the world point X Z and the player walks (runs) there,
//                                    unlocked; stops 1.2 m from it (or at "walkstop"); asked while still walking,
//                                    the point waits its turn (a path of points); "lockon" ends the walk
//   immortal [off]                   the player's health never runs out (F1 without its notification)

#include "SuntaPreCompiled.h"
#include "InputPlayback.h"

#include <glad/glad.h> // before GLFW (InputManager.h), glad must be the first OpenGL header

#include "InputManager.h"
#include "KeyCodes.h"
#include "Log.h"
#include "Audio/Audio.h"
#include "Events/EventBus.h"
#include "Events/EventTypes.h"

#include <stb/stb_image_write.h>

#include <algorithm>
#include <atomic>
#include <thread>

namespace Sunta
{

namespace
{

constexpr int MouseCodeOffset = 10000; // key codes from this up are mouse buttons
constexpr float SlowFrameSeconds = 0.1f; // a frame this long is a hitch the player feels

// Pictures still being written by their own threads (the game quits only when every one is on the disk)
std::atomic<int> picturesBeingWritten{ 0 };

struct TimedCommand
{
	float		time = 0.0f;
	std::string command;
	std::string argument;
	std::string argument2;
	std::string argument3;
};

struct PendingRelease
{
	float time = 0.0f;
	int	  code = 0;
};

struct PendingLook
{
	float	  from = 0.0f;
	float	  to   = 0.0f;
	glm::vec2 total{ 0.0f };
	glm::vec2 sent { 0.0f };
};

bool						isActive  = false;
bool						wantsQuit = false;
std::string					outputFolder;
std::vector<TimedCommand>	commands;
size_t						nextCommand = 0;
std::vector<PendingRelease> releases;
std::vector<PendingLook>	looks;
std::vector<std::string>	shotsToSave;
float						lastTime = 0.0f;
InputPlayback::CommandHandler customHandler;

// Commands for the custom handler that came before it was set (the bot's 'lockon' while the game still loaded):
// handed to it the moment it is set, instead of being lost
std::vector<TimedCommand> waitingForHandler;
std::vector<int>			heldKeys;
std::FILE* videoPipe = nullptr;      // the playthrough video's ffmpeg (SUNTA_RECORD_VIDEO)
bool isVideoOn = true;               // "record off" skips frames
bool hasVideoFailed = false;
std::unordered_set<std::string> sameFrameShots; // names already shot this frame

// "burst NAME SECONDS": every frame is saved until 'until', numbered on from the last burst of the same name
struct PendingBurst
{
	std::string name;
	float		until = 0.0f;
};
std::vector<PendingBurst>			 bursts;
std::unordered_map<std::string, int> burstFrames;

// The pointer of the script ("cursor X Y [SECONDS]": window pixels from the top left), for the editor's GUI to read
struct PendingCursor
{
	float	  from = 0.0f;
	float	  to   = 0.0f;
	glm::vec2 start{ 0.0f };
	glm::vec2 end  { 0.0f };
};
bool						  hasCursor = false;
glm::vec2					  cursor{ 0.0f };
std::vector<PendingCursor>	  cursorMoves;

int ParseKey(std::string name)
{
	std::string lower = name;
	std::transform(lower.begin(), lower.end(), lower.begin(), [](unsigned char c) { return (char)std::tolower(c); });

	if (lower == "mouse1" || lower == "lmb") return MouseCodeOffset + SUNTA_MOUSE_BUTTON_LEFT;
	if (lower == "mouse2" || lower == "rmb") return MouseCodeOffset + SUNTA_MOUSE_BUTTON_RIGHT;
	if (lower == "mouse3" || lower == "mmb") return MouseCodeOffset + SUNTA_MOUSE_BUTTON_MIDDLE;
	if (lower == "space")				 return SUNTA_KEY_SPACE;
	if (lower == "shift")				 return SUNTA_KEY_LEFT_SHIFT;
	if (lower == "ctrl")				 return SUNTA_KEY_LEFT_CONTROL;
	if (lower == "enter")				 return SUNTA_KEY_ENTER;
	if (lower == "esc" || lower == "escape") return SUNTA_KEY_ESCAPE;
	if (lower == "tab")					 return SUNTA_KEY_TAB;
	if (lower == "backspace")			 return SUNTA_KEY_BACKSPACE;
	if (lower == "delete" || lower == "del") return SUNTA_KEY_DELETE;
	if (lower == "up")					 return SUNTA_KEY_UP;
	if (lower == "down")				 return SUNTA_KEY_DOWN;
	if (lower == "left")				 return SUNTA_KEY_LEFT;
	if (lower == "right")				 return SUNTA_KEY_RIGHT;

	if (lower.size() >= 2 && lower[0] == 'f' && std::isdigit((unsigned char)lower[1]))
		return SUNTA_KEY_F1 + std::stoi(lower.substr(1)) - 1;

	if (name.size() == 1)
	{
		const char c = (char)std::toupper((unsigned char)name[0]);
		if ((c >= 'A' && c <= 'Z') || (c >= '0' && c <= '9'))
			return c; // letters and digits share their ASCII codes with GLFW
	}

	SUNTA_ENGINE_LOG_WARNING("InputPlayback: unknown key '{0}'", name);
	return -1;
}

// How long each frame took since the last "fps" command (seconds), to report how smoothly a moment of the game runs
std::vector<float> frameSeconds;
float lastFrameAt = -1.0f;

// Every change of a mouse button the script made, in order, for the editor's GUI (see TakeMouseButtonChanges)
std::vector<std::pair<int, bool>> mouseButtonChanges;
// The same for keys (for the editor's GUI: Enter, Tab, Backspace, Ctrl ... while a script fills its fields)
std::vector<std::pair<int, bool>> keyChanges;

// "type TEXT": letters handed to the GUI one by one, a letter every TypeSecondsPerLetter from 'from'
constexpr float TypeSecondsPerLetter = 0.04f;
struct PendingText
{
	float		from = 0.0f;
	std::string text;
	size_t		sent = 0;
};
std::vector<PendingText> textsToType;
std::string				 typedLetters; // due, not yet taken by the GUI

// "wheel STEPS": the turns of the mouse wheel the GUI has not taken yet
float wheelSteps = 0.0f;

// "view X Y Z PITCH YAW": the editor's free camera, waiting for the scene to take it
bool	  hasEditorView = false;
glm::vec3 editorViewPosition{ 0.0f };
glm::vec2 editorViewAngles{ 0.0f };

void Press(int code)
{
	if (code < 0) return;
	if (std::find(heldKeys.begin(), heldKeys.end(), code) == heldKeys.end())
		heldKeys.push_back(code);
	if (code >= MouseCodeOffset)
	{
		EventBus::Publish(MouseButtonPressedEvent{ code - MouseCodeOffset });
		mouseButtonChanges.push_back({ code - MouseCodeOffset, true });
	}
	else
	{
		EventBus::Publish(KeyPressedEvent{ code });
		keyChanges.push_back({ code, true });
	}
}

void Release(int code)
{
	if (code < 0) return;
	heldKeys.erase(std::remove(heldKeys.begin(), heldKeys.end(), code), heldKeys.end());
	if (code >= MouseCodeOffset)
	{
		EventBus::Publish(MouseButtonReleasedEvent{ code - MouseCodeOffset });
		mouseButtonChanges.push_back({ code - MouseCodeOffset, false });
	}
	else
	{
		EventBus::Publish(KeyReleasedEvent{ code });
		keyChanges.push_back({ code, false });
	}
}

float ToFloat(const std::string& text, float fallback)
{
	try { return text.empty() ? fallback : std::stof(text); }
	catch (...) { return fallback; }
}

bool IsRepeated(const std::string& shotName)
{
	int count = 0;
	for (const TimedCommand& c : commands)
		if (c.command == "shot" && c.argument == shotName && ++count > 1)
			return true;
	return false;
}

void Run(const TimedCommand& c, float now)
{
	if (c.command == "down")
		Press(ParseKey(c.argument));
	else if (c.command == "up")
		Release(ParseKey(c.argument));
	else if (c.command == "tap" || c.command == "hold")
	{
		const int code = ParseKey(c.argument);
		Press(code);
		// A tap is released on the next frame (a tiny delay), so the game sees "pressed this frame"
		releases.push_back({ now + (c.command == "hold" ? ToFloat(c.argument2, 0.5f) : 0.001f), code });
	}
	else if (c.command == "look")
	{
		const float seconds = ToFloat(c.argument3, 0.0f);
		looks.push_back({ now, now + seconds, { ToFloat(c.argument, 0.0f), ToFloat(c.argument2, 0.0f) } });
	}
	else if (c.command == "shot")
	{
		// A name used again (a shot repeated with "every") gets a number: s_000, s_001, ...
		static std::unordered_map<std::string, int> uses;
		const std::string name = c.argument.empty() ? "shot" : c.argument;
		// Two shots of one name due in the same frame would be the same picture: only the first is saved
		if (sameFrameShots.count(name))
			return;
		sameFrameShots.insert(name);
		const int use = uses[name]++;
		char suffix[16];
		std::snprintf(suffix, sizeof(suffix), "_%03d", use);
		shotsToSave.push_back(use == 0 && !IsRepeated(name) ? name : name + suffix);
	}
	else if (c.command == "record")
		isVideoOn = c.argument != "off";
	else if (c.command == "burst")
		bursts.push_back({ c.argument.empty() ? "burst" : c.argument, now + ToFloat(c.argument2, 1.0f) });
	else if (c.command == "cursor")
	{
		const glm::vec2 target{ ToFloat(c.argument, 0.0f), ToFloat(c.argument2, 0.0f) };
		const float seconds = ToFloat(c.argument3, 0.0f);
		if (!hasCursor || seconds <= 0.0f)
			cursor = target;
		else
			cursorMoves.push_back({ now, now + seconds, cursor, target });
		hasCursor = true;
	}
	else if (c.command == "type")
		textsToType.push_back({ now, c.argument, 0 });
	else if (c.command == "wheel")
		wheelSteps += ToFloat(c.argument, 0.0f);
	else if (c.command == "view")
	{
		std::istringstream numbers(c.argument);
		numbers >> editorViewPosition.x >> editorViewPosition.y >> editorViewPosition.z >> editorViewAngles.x >> editorViewAngles.y;
		hasEditorView = true;
	}
	else if (c.command == "log")
		SUNTA_ENGINE_LOG_INFO("InputPlayback [{0}s]: {1} {2} {3}", now, c.argument, c.argument2, c.argument3);
	else if (c.command == "fps")
	{
		// "fps [label]": the frames since the last report - their average and the slowest one (a hitch is felt)
		if (!frameSeconds.empty())
		{
			float sum = 0.0f, slowest = 0.0f;
			for (float seconds : frameSeconds)
			{
				sum += seconds;
				slowest = std::max(slowest, seconds);
			}
			const float average = sum / static_cast<float>(frameSeconds.size());
			// (the log has no number formats: the text is made here)
			char report[160];
			std::snprintf(report, sizeof(report), "fps %s average %.1f (%.1f ms), slowest frame %.1f ms, %d frames",
				c.argument.c_str(), average > 0.0f ? 1.0f / average : 0.0f, average * 1000.0f, slowest * 1000.0f,
				static_cast<int>(frameSeconds.size()));
			SUNTA_ENGINE_LOG_INFO("InputPlayback [{0}s]: {1}", static_cast<int>(now), report);
		}
		frameSeconds.clear();
	}
	else if (c.command == "quit")
		wantsQuit = true;
	else if (!customHandler)
		waitingForHandler.push_back(c);
	else if (!customHandler(c.command, c.argument, c.argument2, c.argument3, now))
		SUNTA_ENGINE_LOG_WARNING("InputPlayback: unknown command '{0}'", c.command);
}

void Load(const std::string& path)
{
	std::ifstream file(path);
	if (!file)
	{
		SUNTA_ENGINE_LOG_ERROR("InputPlayback: can't open '{0}'", path);
		return;
	}

	std::string line;
	while (std::getline(file, line))
	{
		const size_t comment = line.find('#');
		if (comment != std::string::npos)
			line.erase(comment);

		std::istringstream words(line);
		TimedCommand c;
		if (!(words >> c.time >> c.command))
			continue;

		if (c.command == "every")
		{
			float step = 0.0f, until = 0.0f;
			TimedCommand repeated;
			words >> step >> until >> repeated.command >> repeated.argument >> repeated.argument2 >> repeated.argument3;
			for (float t = c.time; step > 0.0f && t <= until; t += step)
			{
				repeated.time = t;
				commands.push_back(repeated);
			}
			continue;
		}

		words >> c.argument;
		// "camera X Y Z TX TY TZ" and "place NAME DX DZ YAW" have more words than three arguments: the bot gets the
		// whole rest of the line in the first one
		if (c.command == "log" || c.command == "camera" || c.command == "place" || c.command == "type" || c.command == "view")
		{
			std::string rest;
			std::getline(words, rest);
			c.argument += rest;
			// (typed text keeps its own spaces: only the one after the command goes)
			if (c.command == "type")
			{
				c.argument = line.substr(line.find("type") + 4);
				if (!c.argument.empty() && c.argument.front() == ' ')
					c.argument.erase(0, 1);
				while (!c.argument.empty() && (c.argument.back() == '\r' || c.argument.back() == ' '))
					c.argument.pop_back();
			}
		}
		else
			words >> c.argument2 >> c.argument3;

		commands.push_back(c);
	}

	std::stable_sort(commands.begin(), commands.end(), [](const TimedCommand& a, const TimedCommand& b) { return a.time < b.time; });
	SUNTA_ENGINE_LOG_INFO("InputPlayback: {0} commands from '{1}'", commands.size(), path);
}

}

void InputPlayback::Init()
{
	const char* script = std::getenv("SUNTA_INPUT_SCRIPT");
	const char* output = std::getenv("SUNTA_TEST_OUT");
	outputFolder = (output && *output) ? output : ".";

	if (!script || !*script)
		return;

	std::error_code ignored;
	std::filesystem::create_directories(outputFolder, ignored);

	Load(script);
	isActive = true;
}

bool InputPlayback::IsActive()
{
	return isActive;
}

void InputPlayback::Update(float now)
{
	if (!isActive)
		return;

	if (lastFrameAt >= 0.0f && now > lastFrameAt)
	{
		frameSeconds.push_back(now - lastFrameAt);
		// A hitch is written where it happened: the lines of the log around it tell what was loaded or started then
		if (now - lastFrameAt > SlowFrameSeconds)
			SUNTA_ENGINE_LOG_WARNING("InputPlayback [{0}s]: slow frame {1} ms", static_cast<int>(now), static_cast<int>((now - lastFrameAt) * 1000.0f));
	}
	lastFrameAt = now;

	for (auto it = releases.begin(); it != releases.end();)
	{
		if (it->time <= now && lastTime < now)
		{
			Release(it->code);
			it = releases.erase(it);
		}
		else
			++it;
	}

	sameFrameShots.clear();
	while (nextCommand < commands.size() && commands[nextCommand].time <= now)
		Run(commands[nextCommand++], now);

	// The bursts save this frame (the one their command ran in, too)
	for (auto it = bursts.begin(); it != bursts.end();)
	{
		if (now > it->until)
		{
			it = bursts.erase(it);
			continue;
		}
		char suffix[16];
		std::snprintf(suffix, sizeof(suffix), "_%03d", burstFrames[it->name]++);
		shotsToSave.push_back(it->name + suffix);
		++it;
	}

	for (auto it = looks.begin(); it != looks.end();)
	{
		const float	   span		= it->to - it->from;
		const float	   progress = span <= 0.0f ? 1.0f : std::clamp((now - it->from) / span, 0.0f, 1.0f);
		const glm::vec2 target	= it->total * progress;
		InputManager::AddMouseDelta(target - it->sent);
		it->sent = target;

		if (progress >= 1.0f)
			it = looks.erase(it);
		else
			++it;
	}

	for (auto it = textsToType.begin(); it != textsToType.end();)
	{
		const size_t due = std::min(it->text.size(), static_cast<size_t>((now - it->from) / TypeSecondsPerLetter) + 1);
		if (due > it->sent)
		{
			typedLetters += it->text.substr(it->sent, due - it->sent);
			it->sent = due;
		}
		if (it->sent >= it->text.size())
			it = textsToType.erase(it);
		else
			++it;
	}

	for (auto it = cursorMoves.begin(); it != cursorMoves.end();)
	{
		const float span = it->to - it->from;
		float k = span <= 0.0f ? 1.0f : std::clamp((now - it->from) / span, 0.0f, 1.0f);
		k = k * k * (3.0f - 2.0f * k);
		cursor = it->start + (it->end - it->start) * k;
		if (k >= 1.0f)
			it = cursorMoves.erase(it);
		else
			++it;
	}

	lastTime = now;
}

bool InputPlayback::TryGetCursor(glm::vec2& outPosition)
{
	if (!isActive || !hasCursor)
		return false;
	outPosition = cursor;
	return true;
}

std::vector<std::pair<int, bool>> InputPlayback::TakeMouseButtonChanges()
{
	std::vector<std::pair<int, bool>> changes;
	changes.swap(mouseButtonChanges);
	return changes;
}

std::vector<std::pair<int, bool>> InputPlayback::TakeKeyChanges()
{
	std::vector<std::pair<int, bool>> changes;
	changes.swap(keyChanges);
	return changes;
}

std::string InputPlayback::TakeTypedText()
{
	std::string letters;
	letters.swap(typedLetters);
	return letters;
}

float InputPlayback::TakeWheelSteps()
{
	const float steps = wheelSteps;
	wheelSteps = 0.0f;
	return steps;
}

bool InputPlayback::TakeEditorView(glm::vec3& outPosition, float& outPitch, float& outYaw)
{
	if (!hasEditorView)
		return false;
	hasEditorView = false;
	outPosition = editorViewPosition;
	outPitch	= editorViewAngles.x;
	outYaw		= editorViewAngles.y;
	return true;
}

bool InputPlayback::IsMouseButtonHeldByScript(int button)
{
	return std::find(heldKeys.begin(), heldKeys.end(), MouseCodeOffset + button) != heldKeys.end();
}

void InputPlayback::RequestShot(const std::string& name)
{
	shotsToSave.push_back(name);
}

// The playthrough video: raw frames piped into ffmpeg, the sound recorded step by step with them (Audio::RecordStep)

float GetRecordStep()
{
	const char* value = std::getenv("SUNTA_FIXED_DT");
	try { const float step = (value && *value) ? std::stof(value) : 0.0f; return step > 0.0f ? step : 1.0f / 30.0f; }
	catch (...) { return 1.0f / 30.0f; }
}

void RecordVideoFrame(unsigned int width, unsigned int height)
{
	const char* video = std::getenv("SUNTA_RECORD_VIDEO");
	if (!video || !*video || hasVideoFailed)
		return;
	const float step = GetRecordStep();
	const bool isWritten = isVideoOn;
	if (isWritten)
	{
		if (!videoPipe)
		{
			const char* ffmpeg = std::getenv("SUNTA_FFMPEG");
			const std::string out = std::filesystem::path(video).replace_extension(".video.mp4").string();
			char size[32];
			std::snprintf(size, sizeof(size), "%u:%u", width & ~1u, height & ~1u);
			const std::string command = std::string("\"\"") + ((ffmpeg && *ffmpeg) ? ffmpeg : "ffmpeg")
				+ "\" -y -loglevel error -f rawvideo -pix_fmt rgb24 -s " + std::to_string(width) + "x" + std::to_string(height)
				+ " -r " + std::to_string(1.0f / step) + " -i - -vf \"vflip,crop=" + size + ":0:0\" -c:v libx264 -preset veryfast -crf 20"
				+ " -pix_fmt yuv420p \"" + out + "\" 2>\"" + out + ".log\"\"";
			#if defined(SUNTA_PLATFORM_WINDOWS)
			videoPipe = _popen(command.c_str(), "wb");
#else
			videoPipe = popen(command.c_str(), "w");
#endif
			if (!videoPipe)
			{
				hasVideoFailed = true;
				SUNTA_ENGINE_LOG_ERROR("InputPlayback: can't start ffmpeg for the video '{0}'", out);
				return;
			}
			SUNTA_ENGINE_LOG_INFO("InputPlayback: recording the playthrough to '{0}' ({1}, {2} fps)", out, size, 1.0f / step);
		}
		std::vector<unsigned char> pixels((size_t)width * height * 3);
		glPixelStorei(GL_PACK_ALIGNMENT, 1);
		glBindFramebuffer(GL_READ_FRAMEBUFFER, 0);
		glReadBuffer(GL_BACK);
		glReadPixels(0, 0, (GLsizei)width, (GLsizei)height, GL_RGB, GL_UNSIGNED_BYTE, pixels.data());
		std::fwrite(pixels.data(), 1, pixels.size(), videoPipe);
	}
	Audio::RecordStep(step, isWritten);
}

void InputPlayback::FinishRecording()
{
	if (videoPipe)
	{
#if defined(SUNTA_PLATFORM_WINDOWS)
		_pclose(videoPipe);
#else
		pclose(videoPipe);
#endif
		videoPipe = nullptr;
	}
}

void InputPlayback::AfterRender(unsigned int width, unsigned int height)
{
	{
		int w = 0, h = 0;
		if (GLFWwindow* context = glfwGetCurrentContext())
			glfwGetFramebufferSize(context, &w, &h);
		if (w > 0 && h > 0)
			RecordVideoFrame((unsigned int)w, (unsigned int)h);
	}
	if (shotsToSave.empty())
		return;

	// The real size of the drawn picture (the window size can differ on high-DPI screens)
	int framebufferWidth = 0, framebufferHeight = 0;
	if (GLFWwindow* context = glfwGetCurrentContext())
		glfwGetFramebufferSize(context, &framebufferWidth, &framebufferHeight);
	if (framebufferWidth > 0 && framebufferHeight > 0)
	{
		width  = (unsigned int)framebufferWidth;
		height = (unsigned int)framebufferHeight;
	}
	if (width == 0 || height == 0)
		return;

	std::vector<unsigned char> pixels((size_t)width * height * 3);
	glPixelStorei(GL_PACK_ALIGNMENT, 1);
	glBindFramebuffer(GL_READ_FRAMEBUFFER, 0);
	glReadBuffer(GL_BACK);
	glReadPixels(0, 0, (GLsizei)width, (GLsizei)height, GL_RGB, GL_UNSIGNED_BYTE, pixels.data());

	// Written by a thread of its own: encoding a PNG takes ~180 ms, which made every picture a hitch of the game
	// (and the test's 'fps' measured the pictures instead of the game)
	std::vector<std::string> paths;
	for (const std::string& name : shotsToSave)
		paths.push_back((std::filesystem::path(outputFolder) / (name + ".png")).string());
	shotsToSave.clear();

	++picturesBeingWritten;
	std::thread([pixels = std::move(pixels), paths = std::move(paths), width, height]() mutable
	{
		// OpenGL's rows go from the bottom up: turned here, not with stb's flag (shared by every thread)
		const size_t row = (size_t)width * 3;
		std::vector<unsigned char> upright(pixels.size());
		for (unsigned int y = 0; y < height; ++y)
			std::copy_n(pixels.data() + (size_t)(height - 1 - y) * row, row, upright.data() + (size_t)y * row);
		for (const std::string& path : paths)
			if (!stbi_write_png(path.c_str(), (int)width, (int)height, 3, upright.data(), (int)row))
				SUNTA_ENGINE_LOG_ERROR("InputPlayback: can't save '{0}'", path);
		--picturesBeingWritten;
	}).detach();
}

bool InputPlayback::WantsQuit()
{
	// (not before the last pictures are on the disk)
	return wantsQuit && picturesBeingWritten.load() == 0;
}

void InputPlayback::SetCommandHandler(CommandHandler handler)
{
	customHandler = std::move(handler);

	for (const TimedCommand& c : waitingForHandler)
		if (!customHandler(c.command, c.argument, c.argument2, c.argument3, c.time))
			SUNTA_ENGINE_LOG_WARNING("InputPlayback: unknown command '{0}'", c.command);
	waitingForHandler.clear();
}

void InputPlayback::PressKey(const std::string& name)
{
	Press(ParseKey(name));
}

void InputPlayback::ReleaseKey(const std::string& name)
{
	Release(ParseKey(name));
}

bool InputPlayback::IsKeyHeldByScript(const std::string& name)
{
	const int code = ParseKey(name);
	return std::find(heldKeys.begin(), heldKeys.end(), code) != heldKeys.end();
}

const std::string& InputPlayback::GetOutputFolder()
{
	return outputFolder;
}

}
