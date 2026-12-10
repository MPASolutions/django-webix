"""The screenshots of the documentation, taken from the pages of the demo.

Starts the demo on a free port with a database of its own (the sample data of demo_data, the same at every run),
logs in as demo/demo, opens the pages of the side menu as a user would and saves each one at 1280x720 in
docs/static/screens/<section>_<page>.png, compressed with pngquant when it is installed.

    make screenshots                                   # every page
    demo/.venv/bin/python demo/screenshots.py --only wizard_steps admin_form --out /tmp/screens

It runs with the python of demo/.venv, where `make demo-setup` installs playwright, and needs the browser of
playwright (`demo/.venv/bin/python -m playwright install --only-shell chromium`). Webix and Font Awesome come from the
same environment variables as `make demo`. Errors of the pages are printed at the end and make the exit status 1.
"""

import argparse
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from urllib.error import URLError
from urllib.request import urlopen

from playwright.sync_api import Error as PlaywrightError, Page, sync_playwright

DEMO_DIR = Path(__file__).resolve().parent
OUT_DIR = DEMO_DIR.parent / "docs" / "static" / "screens"
# the two admin pages are also saved under the names in docs/static that the first page of the documentation shows
LEGACY_NAMES = {"admin_list": "django_webix_admin_list.png", "admin_form": "django_webix_admin_form.png"}


class DemoServer:
    """runserver of the demo on a free port, with a fresh database filled by demo_data"""

    def __init__(self, folder: Path) -> None:
        """The database goes in folder, which the caller removes"""
        self.env = dict(os.environ, DJANGO_WEBIX_DEMO_DATABASE=str(folder / "db.sqlite3"))
        self.process = None
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            self.port = sock.getsockname()[1]
        self.url = f"http://127.0.0.1:{self.port}"

    def manage(self, *args: str) -> None:
        """A management command of the demo, its output only on errors"""
        result = subprocess.run(
            [sys.executable, str(DEMO_DIR / "manage.py"), *args], env=self.env, capture_output=True, text=True
        )
        if result.returncode != 0:
            raise SystemExit(f"manage.py {' '.join(args)} failed:\n{result.stdout}{result.stderr}")

    def start(self) -> None:
        """Database, sample data, then the server, waiting until it answers"""
        self.manage("migrate", "--no-input")
        self.manage("demo_data")
        self.process = subprocess.Popen(
            [sys.executable, str(DEMO_DIR / "manage.py"), "runserver", "--noreload", f"127.0.0.1:{self.port}"],
            env=self.env,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        for attempt in range(60):
            try:
                urlopen(self.url + "/static/webix/webix.min.js", timeout=2)
                return
            except URLError as e:
                if getattr(e, "code", None) == 404:
                    self.stop()
                    raise SystemExit(
                        "The demo does not serve Webix: point DJANGO_WEBIX_DEMO_WEBIX to the codebase folder of Webix"
                        " PRO (webix.min.js and skins/), see 'Demo and tests' in the documentation"
                    )
                time.sleep(0.5)
        self.stop()
        raise SystemExit(f"The demo did not start on {self.url}")

    def stop(self) -> None:
        """Ends the server"""
        if self.process is not None:
            self.process.terminate()
            self.process.wait(timeout=10)
            self.process = None


class Shots:
    """The pages of the documentation: one method per screenshot, the name of the method is the name of the file"""

    def __init__(self, page: Page, out: Path) -> None:
        """Errors of the page are collected from the login on, with the name of the screenshot being taken"""
        self.page = page
        self.out = out
        self.errors = []
        self.current = "login"
        page.on("pageerror", lambda error: self.errors.append(f"{self.current}: {error}"))

    def login(self, url: str) -> None:
        """Logs in as demo/demo and waits for the side menu"""
        self.page.goto(url + "/")
        self.page.locator('[view_id="id_username"] input').fill("demo")
        self.page.locator('[view_id="id_password"] input').fill("demo")
        self.page.locator('[view_id="id_login_button"] button').click()
        self.page.wait_for_function("() => window.demo_open !== undefined")
        self.settle()

    def settle(self, ms: int = 600) -> None:
        """Waits for the requests of the page and for Webix to draw"""
        self.page.wait_for_load_state("networkidle")
        self.page.wait_for_timeout(ms)

    def open(self, key: str) -> None:
        """Opens an entry of the side menu as a click does"""
        self.page.evaluate("(key) => demo_open(key)", key)
        self.settle()

    def load(self, url: str) -> None:
        """Loads a page of the demo in the content area, as the links of the pages do"""
        self.page.evaluate("(url) => load_js(url)", url)
        self.settle()

    def url(self, key: str) -> str:
        """Address of the page of an entry"""
        return self.page.evaluate("(key) => demo_entries[key].url", key)

    def button(self, label: str, index: int = 0) -> None:
        """Clicks a Webix button by its text"""
        self.page.locator(".webix_el_button button", has_text=label).nth(index).click()
        self.settle()

    def set_field(self, name: str, value: str) -> None:
        """Sets a field of the form on screen, found by its name, and fires its change"""
        self.page.evaluate(
            """([name, value]) => {
                var view = $$('content_right').queryView(function (v) { return v.config.name === name; });
                view.setValue(value);
            }""",
            [name, value],
        )

    def save(self, name: str) -> None:
        """Saves the page in name.png"""
        self.page.mouse.move(0, 719)  # no tooltip under the pointer
        self.page.wait_for_timeout(300)
        self.page.screenshot(path=str(self.out / f"{name}.png"))

    def run(self, names: list[str]) -> list[Path]:
        """Takes the screenshots in names, every one when names is empty"""
        done = []
        for name in names or [name for name in dir(self) if name.startswith("shot_")]:
            name = name.removeprefix("shot_")
            self.current = name
            try:
                self.open_home()
                getattr(self, "shot_" + name)()
            except PlaywrightError as e:
                self.errors.append(f"{name}: {e.message.splitlines()[0]}")
                print(f"  {name}.png not taken")
                continue
            self.save(name)
            done.append(self.out / f"{name}.png")
            print(f"  {name}.png")
        return done

    def open_home(self) -> None:
        """Back to the home page, every window closed"""
        self.page.evaluate(
            """() => { document.querySelectorAll('.webix_window').forEach(function (node) {
                var view = $$(node.getAttribute('view_id')); if (view && view.isVisible()) view.hide(); }); }"""
        )
        self.open("demo_home")

    # ########## Generic views ##########

    def shot_generic_list(self) -> None:
        """The list of the books"""
        self.open("library.book.list")

    def shot_generic_create(self) -> None:
        """The empty form saved: the required fields in red"""
        self.open("library.book.create")
        self.button("Save")

    def shot_generic_delete(self) -> None:
        """The delete page of the first book"""
        self.open("library.book.delete")

    def shot_generic_detail(self) -> None:
        """The detail page of the first book"""
        self.open("library.book.detail")

    # ########## Inlines ##########

    def shot_inline_tabular(self) -> None:
        """The chapters as a table"""
        self.open("library.book.inline_tabular")

    def shot_inline_stacked(self) -> None:
        """The reviews as panels"""
        self.open("library.book.inline_stacked")

    def shot_inline_panel(self) -> None:
        """The summary of the first chapter open in its panel"""
        self.open("library.book.inline_panel")
        self.page.locator("[view_id$='-panel-toggle'] button").first.click()
        self.settle()

    # ########## Nested inlines ##########

    def shot_nested_stacked_tabular(self) -> None:
        """A: the table of the paragraphs in the panel of a chapter"""
        self.open("library.book.nested_stacked_tabular")

    def shot_nested_tabular_tabular(self) -> None:
        """The window of the paragraphs of the first chapter"""
        self.open("library.book.nested_tabular_tabular")
        self.button("Paragraphs")

    def shot_nested_tabular_stacked(self) -> None:
        """C: the paragraphs of the first chapter as panels in its window"""
        self.open("library.book.nested_tabular_stacked")
        self.button("Paragraphs")

    def shot_nested_stacked_stacked(self) -> None:
        """D: the paragraphs as panels in the panel of a chapter"""
        self.open("library.book.nested_stacked_stacked")

    # ########## Admin ##########

    def shot_admin_list(self) -> None:
        """The list of the books in the admin"""
        self.open("dwadmin:library.book.list")

    def shot_admin_form(self) -> None:
        """The first book of the list, with chapters and reviews as inlines"""
        self.open("dwadmin:library.book.list")
        self.page.locator(".webix_ss_center .webix_cell").first.click()
        self.settle(1000)

    def shot_admin_authors(self) -> None:
        """The authors with the column computed by the queryset"""
        self.open("dwadmin:library.author.list")

    # ########## Wizard ##########

    def shot_wizard_step(self) -> None:
        """The first step of a new book"""
        self.open("library.book.wizard_create")

    def shot_wizard_inline(self) -> None:
        """The step of the chapters of a saved book, a step with an inline"""
        self.open("library.book.wizard_nested_update")
        self.load(self.url("library.book.wizard_nested_update") + "?_step=chapters")

    def shot_wizard_summary(self) -> None:
        """A saved book opens on its summary"""
        self.open("library.book.wizard_nested_update")

    def shot_wizard_to_check(self) -> None:
        """Pages changed on Details: Chapters, which depends on them, turns orange"""
        self.open("library.book.wizard_depends_create")
        url = self.url("library.book.wizard_nested_update").replace("/books-nested/", "/books-depends/")
        self.load(url + "?_step=details")
        self.set_field("pages", "999")
        self.button("Next")

    # ########## Contrib ##########

    def shot_contrib_filter(self) -> None:
        """The list with the Advanced filter button"""
        self.open("library.book.saved_filters")

    def shot_contrib_extra_fields(self) -> None:
        """The members, whose extra fields are hidden columns"""
        self.open("dwadmin:library.member.list")

    def shot_contrib_extra_fields_definitions(self) -> None:
        """The definitions of the extra fields"""
        self.open("dwadmin:dwextra_fields.modelfield.list")

    def shot_contrib_validator(self) -> None:
        """The import page of the validator"""
        self.open("library.book.import")

    def shot_contrib_sender(self) -> None:
        """The recipients of the sender"""
        self.open("dwsender.list")

    def shot_contrib_commands_manager(self) -> None:
        """The commands that can be run"""
        self.open("dwcommands_manager.commandexecution.list")

    def shot_contrib_tutorial(self) -> None:
        """The list of the manuals"""
        self.open("dwtutorial.tutorialitem.list")

    def shot_contrib_auth(self) -> None:
        """The request of a new password"""
        self.open("dwauth.password_reset.form")


def compress(files: list[Path]) -> None:
    """pngquant in place, when it is installed: the images of the documentation stay small"""
    if shutil.which("pngquant") is None:
        print("pngquant not found: the images are saved without compression (apt install pngquant)")
        return
    for file in files:
        subprocess.run(
            ["pngquant", "--force", "--skip-if-larger", "--quality", "70-95", "--output", str(file), str(file)],
            check=False,
        )


def main() -> int:
    """Starts the demo, takes the screenshots, stops the demo"""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", type=Path, default=OUT_DIR, help="folder of the images (default: %(default)s)")
    parser.add_argument("--only", nargs="*", default=[], help="names of the images to take, without .png")
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)

    folder = Path(tempfile.mkdtemp(prefix="django-webix-screens-"))
    server = DemoServer(folder)
    try:
        server.start()
        print(f"Demo on {server.url}, images in {args.out}")
        with sync_playwright() as p:
            browser = p.chromium.launch()
            shots = Shots(browser.new_page(viewport={"width": 1280, "height": 720}), args.out)
            shots.login(server.url)
            files = shots.run(args.only)
            browser.close()
    finally:
        server.stop()
        shutil.rmtree(folder, ignore_errors=True)
    compress(files)
    if args.out == OUT_DIR:
        for file in files:
            if file.stem in LEGACY_NAMES:
                shutil.copyfile(file, OUT_DIR.parent / LEGACY_NAMES[file.stem])
    for error in shots.errors:
        print("page error:", error)
    return 1 if shots.errors else 0


if __name__ == "__main__":
    sys.exit(main())
