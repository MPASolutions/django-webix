from collections import namedtuple

from ua_parser import user_agent_parser

# The families below and the order of the tests in UserAgent are those of user-agents 2.2.0: they decide
# is_mobile, is_tablet and the other properties, so they stay as they are. They keep the public names of
# user_agents.parsers
MOBILE_DEVICE_FAMILIES = (
    "iPhone",
    "iPod",
    "Generic Smartphone",
    "Generic Feature Phone",
    "PlayStation Vita",
    "iOS-Device",
)

PC_OS_FAMILIES = (
    "Windows 95",
    "Windows 98",
    "Solaris",
)

MOBILE_OS_FAMILIES = (
    "Windows Phone",
    "Windows Phone OS",
    "Symbian OS",
    "Bada",
    "Windows CE",
    "Windows Mobile",
    "Maemo",
)

MOBILE_BROWSER_FAMILIES = (
    "IE Mobile",
    "Opera Mobile",
    "Opera Mini",
    "Chrome Mobile",
    "Chrome Mobile WebView",
    "Chrome Mobile iOS",
)

TABLET_DEVICE_FAMILIES = (
    "iPad",
    "BlackBerry Playbook",
    "Blackberry Playbook",
    "Kindle",
    "Kindle Fire",
    "Kindle Fire HD",
    "Galaxy Tab",
    "Xoom",
    "Dell Streak",
)

TOUCH_CAPABLE_OS_FAMILIES = (
    "iOS",
    "Android",
    "Windows Phone",
    "Windows CE",
    "Windows Mobile",
    "Firefox OS",
    "MeeGo",
)

TOUCH_CAPABLE_DEVICE_FAMILIES = (
    "BlackBerry Playbook",
    "Blackberry Playbook",
    "Kindle Fire",
)

EMAIL_PROGRAM_FAMILIES = {
    "Outlook",
    "Windows Live Mail",
    "AirMail",
    "Apple Mail",
    "Thunderbird",
    "Lightning",
    "ThunderBrowse",
    "The Bat!",
    "Lotus Notes",
    "IBM Notes",
    "Barca",
    "MailBar",
    "kmail2",
    "YahooMobileMail",
}

Browser = namedtuple("Browser", ["family", "version", "version_string"])
OperatingSystem = namedtuple("OperatingSystem", ["family", "version", "version_string"])
Device = namedtuple("Device", ["family", "brand", "model"])


def parse_version(
    major: str | None = None,
    minor: str | None = None,
    patch: str | None = None,
) -> tuple[int | str, ...]:
    """Version as a tuple without the missing parts, numbers as int"""
    return tuple(int(part) if part.isdigit() else part for part in (major, minor, patch) if part is not None)


class UserAgent:
    """user_agents.parsers.UserAgent: the parsed User-Agent and its properties"""

    def __init__(self, user_agent_string: str) -> None:
        """Browser, operating system and device of a User-Agent, as user_agents.parse() reads them"""
        # The dict API of ua-parser, as in user-agents: ua_parser.parse() strips the device family and drops an
        # empty version part, so its results differ on some user agents
        result = user_agent_parser.Parse(user_agent_string)
        self.ua_string = user_agent_string
        # patch_minor is not part of the version, as in user-agents
        version = parse_version(result["os"]["major"], result["os"]["minor"], result["os"]["patch"])
        self.os = OperatingSystem(result["os"]["family"], version, ".".join(str(part) for part in version))
        browser = result["user_agent"]
        version = parse_version(browser["major"], browser["minor"], browser["patch"])
        self.browser = Browser(browser["family"], version, ".".join(str(part) for part in version))
        self.device = Device(result["device"]["family"], result["device"]["brand"], result["device"]["model"])

    def __str__(self) -> str:
        """Device, operating system and browser, as in user-agents"""
        return f"{self.get_device()} / {self.get_os()} / {self.get_browser()}"

    def _is_android_tablet(self) -> bool:
        """Newer Android tablets do not have Mobile in their user agent, older ones like Galaxy Tab still have it"""
        return "Mobile Safari" not in self.ua_string and self.browser.family != "Firefox Mobile"

    def _is_blackberry_touch_capable_device(self) -> bool:
        """Blackberry Bold Touch series begins with 99XX, Storm with 95XX"""
        return "Blackberry 99" in self.device.family or "Blackberry 95" in self.device.family

    def get_device(self) -> str:
        """PC or the device family"""
        return self.is_pc and "PC" or self.device.family

    def get_os(self) -> str:
        """Operating system family and version"""
        return f"{self.os.family} {self.os.version_string}".strip()

    def get_browser(self) -> str:
        """Browser family and version"""
        return f"{self.browser.family} {self.browser.version_string}".strip()

    @property
    def is_tablet(self) -> bool:
        """iPad, Kindle, Galaxy Tab and the other tablets, Android without Mobile Safari, Windows RT"""
        if self.device.family in TABLET_DEVICE_FAMILIES:
            return True
        if self.os.family == "Android" and self._is_android_tablet():
            return True
        if self.os.family == "Windows" and self.os.version_string.startswith("RT"):
            return True
        return self.os.family == "Firefox OS" and "Mobile" not in self.browser.family

    @property
    def is_mobile(self) -> bool:
        """Phones: mobile devices and browsers, Android and Firefox OS that are not tablets, mobile systems"""
        if self.device.family in MOBILE_DEVICE_FAMILIES:
            return True
        if self.browser.family in MOBILE_BROWSER_FAMILIES:
            return True
        # Android and Firefox OS are mobile when they are not tablets
        if self.os.family in ("Android", "Firefox OS") and not self.is_tablet:
            return True
        if self.os.family == "BlackBerry OS" and self.device.family != "Blackberry Playbook":
            return True
        if self.os.family in MOBILE_OS_FAMILIES:
            return True
        if "J2ME" in self.ua_string or "MIDP" in self.ua_string:
            return True
        # Google's mobile spiders
        if "iPhone;" in self.ua_string or "Googlebot-Mobile" in self.ua_string:
            return True
        if self.device.family == "Spider" and "Mobile" in self.browser.family:
            return True
        return "NokiaBrowser" in self.ua_string and "Mobile" in self.ua_string

    @property
    def is_touch_capable(self) -> bool:
        """Touch screens: iOS, Android, mobile Windows, Kindle Fire, BlackBerry touch phones"""
        if self.os.family in TOUCH_CAPABLE_OS_FAMILIES:
            return True
        if self.device.family in TOUCH_CAPABLE_DEVICE_FAMILIES:
            return True
        if self.os.family == "Windows":
            if self.os.version_string.startswith(("RT", "CE")):
                return True
            if self.os.version_string.startswith("8") and "Touch" in self.ua_string:
                return True
        return "BlackBerry" in self.os.family and self._is_blackberry_touch_capable_device()

    @property
    def is_pc(self) -> bool:
        """Windows, Mac and Linux desktops"""
        if (
            "Windows NT" in self.ua_string
            or self.os.family in PC_OS_FAMILIES
            or self.os.family == "Windows"
            and self.os.version_string == "ME"
        ):
            return True
        if self.os.family == "Mac OS X" and "Silk" not in self.ua_string:
            return True
        # Maemo has Linux and X11 in the user agent but it is not a PC
        if "Maemo" in self.ua_string:
            return False
        if "Chrome OS" in self.os.family:
            return True
        return "Linux" in self.ua_string and "X11" in self.ua_string

    @property
    def is_bot(self) -> bool:
        """Crawlers and spiders"""
        return self.device.family == "Spider"

    @property
    def is_email_client(self) -> bool:
        """Outlook, Thunderbird and the other mail programs"""
        return self.browser.family in EMAIL_PROGRAM_FAMILIES


def parse(user_agent_string: str) -> UserAgent:
    """UserAgent of a User-Agent string, as user_agents.parse()"""
    return UserAgent(user_agent_string)
