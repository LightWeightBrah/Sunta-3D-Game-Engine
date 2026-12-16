#pragma once
#include <filesystem>

namespace Sunta
{

// A project can need files that are not in its repository (somebody else's videos or music it is only allowed to
// download, large generated assets). It says so in "Tools/project_setup.json":
//     {
//         "title":   "Film media",
//         "message": "What is missing and what the download does",
//         "check_files": [ "res/Videos/intro.mpg" ],          (relative to the project folder)
//         "command_windows": "Tools/get_film_media.bat",      (run with a double click: a console shows its progress)
//         "command_unix":    "Tools/get_film_media.sh"
//     }
// When the editor opens such a project and one of the check files is missing, it asks once whether to run the command,
// so nobody has to type the setup into a console
class ProjectSetupDialog
{
public:
	// Reads the project's setup file and opens the question when a check file is missing
	static void CheckProject(const std::filesystem::path& projectDirectory);

	// Draws the question when there is one. Call once per frame, outside of any menu
	static void Draw();
};

}
