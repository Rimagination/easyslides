import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


class ProjectBackedSkillDocsTests(unittest.TestCase):
    def test_architecture_doc_declares_layered_project_backed_skill(self):
        text = (ROOT / "ARCHITECTURE.md").read_text(encoding="utf-8")

        self.assertIn("project-backed Codex skill", text)
        self.assertIn("Skill = task router and operating guide", text)
        self.assertIn("Workflows = task-specific protocols", text)
        self.assertIn("Scripts = local execution engine", text)
        self.assertIn("one production PPTX backend", text)
        self.assertIn("Path E: Slide Image Reconstruction", text)

    def test_install_doc_declares_installation_levels(self):
        text = (ROOT / "INSTALL.md").read_text(encoding="utf-8")

        self.assertIn("Minimal Skill Install", text)
        self.assertIn("Full Local Runtime", text)
        self.assertIn("Developer Mode", text)
        self.assertIn("Portable Plugin Bundle", text)
        self.assertIn("Real PPTX generation requires the repository runtime or its complete portable bundle", text)
        self.assertIn("EasySlides is a project-backed skill", text)

    def test_agent_install_is_visible_before_production_guidance(self):
        for name in ("README.md", "README.en.md"):
            path = ROOT / name
            text = path.read_text(encoding="utf-8")
            first = text.split('<a id="examples">', 1)[0]
            self.assertIn("Rimagination/easyslides/main/AGENT_INSTALL.md", first)
            self.assertIn("Rimagination/easyslides/main/AGENT_UPDATE.md", first)
            self.assertIn("node install.mjs update codex", first)
            self.assertIn("dsh plugin --profile desktop add easyslides@latest", first)
            self.assertIn("EasySlides-agent-install.zip", first)
            self.assertIn("npx --yes --ignore-scripts easyslides@latest install codex", first)
            self.assertIn("node install.mjs bootstrap codex", first)
        for name in ("SKILL.md", "skills/easyslides/SKILL.md"):
            first = (ROOT / name).read_text(encoding="utf-8").split("## Presentation tasks", 1)[0]
            self.assertIn("AGENT_INSTALL.md", first)
            self.assertIn("AGENT_UPDATE.md", first)
            self.assertIn("already_installed", first)
            self.assertIn("node dsh/install.mjs bootstrap codex", first)
        self.assertTrue((ROOT / "dsh/install.mjs").is_file())
        self.assertTrue((ROOT / "AGENT_INSTALL.md").is_file())
        self.assertTrue((ROOT / "AGENT_UPDATE.md").is_file())

    def test_readme_and_skill_link_architecture_and_install(self):
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        skill = (ROOT / "SKILL.md").read_text(encoding="utf-8")

        for text in (readme, skill):
            self.assertIn("ARCHITECTURE.md", text)
            self.assertIn("INSTALL.md", text)
        self.assertIn("full repository and dependencies", readme)
        self.assertIn("project-backed", skill)


if __name__ == "__main__":
    unittest.main()
