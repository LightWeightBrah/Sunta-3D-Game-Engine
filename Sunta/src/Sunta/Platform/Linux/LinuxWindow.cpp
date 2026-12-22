#include "Core/SuntaPreCompiled.h"
#include "LinuxWindow.h"
#include "LinuxOpenGLEditorGUIBackend.h"

namespace Sunta
{

LinuxWindow::LinuxWindow(const std::string& title, int width, int height, bool fullscreen)
	: implementation(title, width, height, fullscreen)
{
	
}

LinuxWindow::~LinuxWindow() = default;

void LinuxWindow::Update()
{
	implementation.Update();
}

void LinuxWindow::EnableMouseCursor(bool enabled)
{
	implementation.EnableMouseCursor(enabled);
}

void LinuxWindow::SetAsGraphicsTarget()
{
	implementation.SetAsGraphicsTarget();
}

void LinuxWindow::Show()
{
	implementation.Show();
}

void LinuxWindow::Hide()
{
	implementation.Hide();
}

void LinuxWindow::SetTitle(const std::string& title)
{
	implementation.SetTitle(title);
}

bool LinuxWindow::SetIcon(const std::string& imagePath)
{
	return implementation.SetIcon(imagePath);
}

void LinuxWindow::SetVSync(bool enabled)
{
	implementation.SetVSync(enabled);
}

void LinuxWindow::SetFullscreen(bool enabled)
{
	implementation.SetFullscreen(enabled);
}

void LinuxWindow::CenterOnScreen()
{
	implementation.CenterOnScreen();
}

void LinuxWindow::Maximize()
{
	implementation.Maximize();
}

std::unique_ptr<Sunta::EditorGUIBackend> LinuxWindow::CreateGUIBackend()
{
	return std::make_unique<LinuxOpenGLEditorGUIBackend>();
}

}
