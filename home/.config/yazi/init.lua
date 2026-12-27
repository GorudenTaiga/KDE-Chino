-- Yazi init.lua — Plugin setup (git + full-border Catppuccin)
local ok_border, full_border = pcall(require, "full-border")
if ok_border then
	full_border:setup({ type = ui.Border.ROUNDED })
end

local ok_git, git = pcall(require, "git")
if ok_git then
	git:setup()
end
