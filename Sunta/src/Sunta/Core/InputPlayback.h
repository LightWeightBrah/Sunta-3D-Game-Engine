#pragma once

#include <glm/glm.hpp>
#include <functional>
#include <string>
#include <utility>
#include <vector>

namespace Sunta
{
	// Plays keyboard and mouse input from a text file, so automated tests can really play a game
	// (attack, block, dodge, lock on) and save frames at exact moments. Off unless SUNTA_INPUT_SCRIPT is set.
	//
	// One command per line: "<seconds> <command> <arguments>", '#' starts a comment. Times count from the first frame.
	//   down KEY / up KEY            press / release (KEY: W, Space, Shift, Ctrl, Enter, Esc, Tab, F1..F12, 0..9, Mouse1/Mouse2)
	//   tap KEY                      press now, release next frame
	//   hold KEY SECONDS             press now, release later
	//   look DX DY [SECONDS]         move the mouse by DX, DY pixels (spread over SECONDS)
	//   cursor X Y [SECONDS]         the editor GUI's pointer (drawn on the frames); type TEXT: letters into its field
	//   every STEP UNTIL COMMAND...  repeat COMMAND every STEP seconds until the time UNTIL
	//   shot NAME                    save the frame as NAME.png in SUNTA_TEST_OUT (default: the working folder)
	//   burst NAME SECONDS           save every frame for SECONDS as NAME_000.png, NAME_001.png...
	//   log TEXT                     write TEXT to the log (marks a moment in the combat log)
	//   fps [LABEL]                  log the frames since the last fps: average FPS and the slowest frame (ms)
	//   quit                         close the game
	// Other commands go to the handler set with SetCommandHandler (the gameplay test bot: lockon, approach, fight)
	// Every command of both, with its full syntax: the comment at the top of InputPlayback.cpp
	class InputPlayback
	{
	public:
		static void Init();
		static bool IsActive();

		// Before the frame's input is processed: sends what is due
		static void Update(float secondsSinceStart);

		// After the frame is drawn (before swapping): saves requested frames
		static void AfterRender(unsigned int width, unsigned int height);

		// A picture of what is drawn now saved by the next AfterRender, outside the script's own shots (the loading
		// screen records itself once this way: it is drawn before the script's time starts)
		static void RequestShot(const std::string& name);

		static bool WantsQuit();
		// The playthrough video's ffmpeg is closed (its file finished): when the game ends
		static void FinishRecording();

		// Commands this class doesn't know (command, three arguments, time). Returns false for an unknown one
		using CommandHandler = std::function<bool(const std::string&, const std::string&, const std::string&, const std::string&, float)>;
		static void SetCommandHandler(CommandHandler handler);

		// For the test bot: press / release a key by its script name (W, Shift, Mouse1 ...)
		static void PressKey(const std::string& name);
		static void ReleaseKey(const std::string& name);
		static bool IsKeyHeldByScript(const std::string& name);

		// The presses and releases of mouse buttons (0 left, 1 right, 2 middle) the script made since the last call, in
		// order: a slow frame may hold several (the second click of a double click), each must reach the GUI
		static std::vector<std::pair<int, bool>> TakeMouseButtonChanges();
		// The same for the keyboard (key codes of KeyCodes.h), and the letters of "type TEXT" that are due: a script
		// fills the editor's fields as a person would (in a recording the text appears letter by letter)
		static std::vector<std::pair<int, bool>> TakeKeyChanges();
		static std::string TakeTypedText();
		// Whether the script holds a mouse button now (0 left): the drawn pointer shows a click
		static bool IsMouseButtonHeldByScript(int button);
		// "view X Y Z PITCH YAW" of the script, once: where the editor's free camera is put
		// "wheel STEPS" of the script since the last call (the GUI scrolls the panel under the pointer)
		static float TakeWheelSteps();
		static bool TakeEditorView(glm::vec3& outPosition, float& outPitch, float& outYaw);

		// The script's pointer ("cursor X Y [SECONDS]", window pixels), false while the script never set it: the
		// editor's GUI takes it and the script's mouse buttons, so a test can click through the editor
		static bool TryGetCursor(glm::vec2& outPosition);

		// Folder for test output (frames, combat log)
		static const std::string& GetOutputFolder();
	};
}
