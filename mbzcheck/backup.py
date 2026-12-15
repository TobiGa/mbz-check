"""Reads a Moodle course backup (.mbz) into memory and gives typed access to its XML files."""

from __future__ import annotations

import io
import tarfile
import xml.etree.ElementTree as ET
import zipfile
from dataclasses import dataclass
from pathlib import Path

NULL = "$@NULL@$"
MAIN = "moodle_backup.xml"


class ArchiveError(Exception):
    """The file is not a readable tar.gz or zip archive."""


def text(element: ET.Element | None, path: str) -> str | None:
    """Text of a child element; None if element or child is missing or holds Moodle's NULL marker."""
    if element is None:
        return None
    value = element.findtext(path)
    if value is None or value == NULL:
        return None
    return value


def number(element: ET.Element | None, path: str, default: float = 0.0) -> float:
    value = text(element, path)
    try:
        return float(value) if value not in (None, "") else default
    except ValueError:
        return default


@dataclass(frozen=True)
class Activity:
    moduleid: str
    sectionid: str
    modulename: str
    directory: str
    title: str

    @property
    def label(self) -> str:
        return f"{self.modulename} „{self.title}“ (ID {self.moduleid})"


@dataclass(frozen=True)
class Section:
    sectionid: str
    directory: str
    title: str


class Backup:
    def __init__(self, files: dict[str, bytes], nested_root: str = "") -> None:
        self.files = files
        self.nested_root = nested_root
        self.xml_errors: dict[str, str] = {}
        self._cache: dict[str, ET.Element | None] = {}

    @classmethod
    def from_path(cls, path: str | Path) -> "Backup":
        data = Path(path).read_bytes()
        if data[:2] == b"\x1f\x8b":
            try:
                with tarfile.open(fileobj=io.BytesIO(data), mode="r:gz") as tar:
                    files = {m.name: tar.extractfile(m).read() for m in tar.getmembers() if m.isfile()}
            except (tarfile.TarError, OSError, EOFError) as error:
                raise ArchiveError(f"Das tar.gz-Archiv ist beschädigt: {error}") from error
        elif data[:4] == b"PK\x03\x04":
            try:
                with zipfile.ZipFile(io.BytesIO(data)) as zipped:
                    files = {n: zipped.read(n) for n in zipped.namelist() if not n.endswith("/")}
            except (zipfile.BadZipFile, OSError) as error:
                raise ArchiveError(f"Das zip-Archiv ist beschädigt: {error}") from error
        else:
            raise ArchiveError("Die Datei ist weder ein .tar.gz- noch ein .zip-Archiv.")
        return cls.from_files(files)

    @classmethod
    def from_files(cls, files: dict[str, bytes]) -> "Backup":
        files = {name.removeprefix("./"): content for name, content in files.items()}
        if MAIN in files:
            return cls(files)
        candidates = sorted((n for n in files if n.endswith("/" + MAIN)), key=lambda n: n.count("/"))
        if not candidates:
            return cls(files)
        root = candidates[0][: -len(MAIN)]
        return cls({n[len(root):]: c for n, c in files.items() if n.startswith(root)}, nested_root=root)

    def has(self, name: str) -> bool:
        return name in self.files

    def xml(self, name: str) -> ET.Element | None:
        if name not in self._cache:
            root = None
            if name in self.files:
                try:
                    root = ET.fromstring(self.files[name])
                except ET.ParseError as error:
                    self.xml_errors[name] = str(error)
            self._cache[name] = root
        return self._cache[name]

    def main(self) -> ET.Element | None:
        return self.xml(MAIN)

    def course(self) -> ET.Element | None:
        return self.xml("course/course.xml")

    def activities(self) -> list[Activity]:
        main = self.main()
        if main is None:
            return []
        return [
            Activity(text(a, "moduleid") or "", text(a, "sectionid") or "", text(a, "modulename") or "",
                     text(a, "directory") or "", text(a, "title") or "")
            for a in main.iterfind("information/contents/activities/activity")
        ]

    def sections(self) -> list[Section]:
        main = self.main()
        if main is None:
            return []
        return [
            Section(text(s, "sectionid") or "", text(s, "directory") or "", text(s, "title") or "")
            for s in main.iterfind("information/contents/sections/section")
        ]

    def module(self, act: Activity) -> ET.Element | None:
        return self.xml(f"{act.directory}/module.xml")

    def instance(self, act: Activity) -> ET.Element | None:
        root = self.xml(f"{act.directory}/{act.modulename}.xml")
        return None if root is None else root.find(act.modulename)

    def grade_items(self, act: Activity) -> list[ET.Element]:
        root = self.xml(f"{act.directory}/grades.xml")
        return [] if root is None else root.findall("grade_items/grade_item")

    def main_grade_item(self, act: Activity) -> ET.Element | None:
        for item in self.grade_items(act):
            if (text(item, "itemtype") == "mod" and text(item, "itemmodule") == act.modulename
                    and text(item, "itemnumber") == "0"):
                return item
        return None
