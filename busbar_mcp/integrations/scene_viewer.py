"""Open a demo export from a Kit-based application's Python environment."""

from pathlib import Path

import omni.usd


async def open_demo(scene_path: str):
    path = Path(scene_path).expanduser().resolve(strict=True)
    opened, error = await omni.usd.get_context().open_stage_async(str(path))
    if not opened:
        raise RuntimeError(f"The 3D viewer could not open the busbar scene: {error}")
