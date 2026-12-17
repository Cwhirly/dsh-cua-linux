from dataclasses import dataclass


@dataclass(frozen=True)
class Options:
    backend: str = "auto"
    wdotool_path: str | None = None
    grim_path: str | None = None
    xdotool_path: str | None = None
    import_path: str | None = None
    type_delay_ms: int = 12
    input_blocked: bool = False

    @classmethod
    def from_env(cls, env) -> "Options":
        try:
            delay = max(0, int(env.get("DSH_CUA_LINUX_TYPE_DELAY_MS", "12")))
        except ValueError:
            delay = 12
        blocked = str(env.get("DSH_CUA_LINUX_INPUT_BLOCKED", "0")).strip().lower()
        return cls(
            backend=env.get("DSH_CUA_LINUX_BACKEND", "auto"),
            wdotool_path=env.get("DSH_CUA_LINUX_WDOTOOL"),
            grim_path=env.get("DSH_CUA_LINUX_GRIM"),
            xdotool_path=env.get("DSH_CUA_LINUX_XDOTOOL"),
            import_path=env.get("DSH_CUA_LINUX_IMPORT"),
            type_delay_ms=delay,
            input_blocked=blocked in {"1", "true", "yes", "on"},
        )
