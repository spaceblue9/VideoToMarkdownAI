"""Template loader — default template + user override folder (validated render)."""
from __future__ import annotations

from pathlib import Path

from jinja2 import Environment, FileSystemLoader, StrictUndefined, select_autoescape

from ..core.errors import ExportFailed

TEMPLATE_NAME = "default_th.md.j2"


def default_template_dir() -> Path:
    # repo layout: <root>/templates ; frozen: <_MEIPASS>/templates (T501)
    from ..core.paths import resource_root

    return resource_root() / "templates"


def get_environment(template_dir: Path | None = None, user_template_dir: str | None = None):
    dirs = []
    if user_template_dir:
        p = Path(user_template_dir)
        if not p.is_dir():
            raise ExportFailed(f"template folder ไม่พบ: {p}")
        dirs.append(str(p))
    dirs.append(str(template_dir or default_template_dir()))
    env = Environment(
        loader=FileSystemLoader(dirs),
        autoescape=select_autoescape(disabled_extensions=("md.j2",), default_for_string=False),
        undefined=StrictUndefined,
        trim_blocks=True,
        lstrip_blocks=True,
        keep_trailing_newline=True,
    )
    return env


def render_markdown(context: dict, template_name: str = TEMPLATE_NAME,
                    template_dir: Path | None = None, user_template_dir: str | None = None) -> str:
    env = get_environment(template_dir, user_template_dir)
    try:
        tpl = env.get_template(template_name)
    except Exception as e:
        raise ExportFailed(f"โหลด template '{template_name}' ไม่สำเร็จ: {e}") from e
    try:
        return tpl.render(**context)
    except Exception as e:
        raise ExportFailed(f"render template ไม่สำเร็จ: {e}") from e
