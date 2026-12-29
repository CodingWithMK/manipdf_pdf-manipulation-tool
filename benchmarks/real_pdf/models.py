from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Profile:
    pages: int
    words: tuple[str, ...]
    images: int
    ocr: bool
    pixels: int
    largest: int


@dataclass(frozen=True)
class Case:
    name: str
    action: str
    depends: tuple[str, ...] = ()
    skip: str = ""
    angle: int = 90


@dataclass(frozen=True)
class Job:
    case: Case
    inputs: list[Path]
    folder: Path
    profile: Profile
    password: str
    timeout: float

    @property
    def output(self):
        return self.folder / "result.pdf"

    @property
    def indices(self):
        return list(dict.fromkeys([0, self.profile.pages - 1]))

    @property
    def term(self):
        return (
            self.profile.words[
                int(self.case.action == "edit-text" and len(self.profile.words) > 1)
            ]
            if self.profile.words
            else ""
        )

    @property
    def secret(self):
        return self.password + ("x" if self.case.action == "wrong-password" else "")

    @property
    def expected_error(self):
        return self.case.action in ("wrong-password", "no-match")
