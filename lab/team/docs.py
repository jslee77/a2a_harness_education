"""사내 문서 폴더(data/)를 읽는 함수."""
import csv
import io

from team.settings import ROOT

DATA = ROOT / "data"
ENCODINGS = ("utf-8-sig", "cp949")  # 한글 엑셀이 저장한 CSV는 cp949다


class DocNotFound(Exception):
    pass


def list_names() -> list[str]:
    files = (p for p in DATA.rglob("*") if p.is_file() and not p.name.startswith("."))
    return sorted(p.relative_to(DATA).as_posix() for p in files)


def read(name: str) -> str:
    """목록에 있는 이름만 연다. 폴더 밖의 파일은 목록에 없으므로 열리지 않는다."""
    if name not in list_names():
        raise DocNotFound(f"'{name}' 문서가 없습니다. list_docs로 이름을 확인하세요.")
    for encoding in ENCODINGS:
        try:
            return (DATA / name).read_text(encoding=encoding)
        except UnicodeDecodeError:
            continue
    raise DocNotFound(f"'{name}'은 글자로 된 문서가 아니어서 열 수 없습니다. .md나 .csv로 바꿔 넣으세요.")


def read_table(name: str) -> list[dict[str, str]]:
    return list(csv.DictReader(io.StringIO(read(name))))
