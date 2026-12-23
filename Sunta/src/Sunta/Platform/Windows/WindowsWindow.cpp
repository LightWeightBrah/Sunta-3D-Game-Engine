#include "Core/SuntaPreCompiled.h"
#include "WindowsWindow.h"
#include "WindowsOpenGLEditorGUIBackend.h"

namespace Sunta
{

WindowsWindow::WindowsWindow(const std::string& title, int width, int height, bool fullscreen)
	: implementation(title, width, height, fullscreen)
{
	
}

WindowsWindow::~WindowsWindow() = default;

void WindowsWindow::Update()
{
	implementation.Update();
}

void WindowsWindow::EnableMouseCursor(bool enabled)
{
	implementation.EnableMouseCursor(enabled);
}

void WindowsWindow::SetAsGraphicsTarget()
{
	implementation.SetAsGraphicsTarget();
}


void WindowsWindow::Show()
{
	implementation.Show();
}

void WindowsWindow::Hide()
{
	implementation.Hide();
}

void WindowsWindow::SetTitle(const std::string& title)
{
	implementation.SetTitle(title);
}

bool WindowsWindow::SetIcon(const std::string& imagePath)
{
	return implementation.SetIcon(imagePath);
}

void WindowsWindow::SetVSync(bool enabled)
{
	implementation.SetVSync(enabled);
}

void WindowsWindow::SetFullscreen(bool enabled)
{
	implementation.SetFullscreen(enabled);
}

void WindowsWindow::CenterOnScreen()
{
	implementation.CenterOnScreen();
}

void WindowsWindow::Maximize()
{
	implementation.Maximize();
}

std::unique_ptr<Sunta::EditorGUIBackend> WindowsWindow::CreateGUIBackend()
{
	return std::make_unique<WindowsOpenGLEditorGUIBackend>();
}

}
