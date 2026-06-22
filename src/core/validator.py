import re

# Standard validation rules for known critical keys (case-insensitive match)
VALIDATION_RULES = {
    "ugridstoload": {
        "label": "Grids To Load",
        "description": "Controls the distance of active world cells loaded around the player.",
        "min": 5,
        "max": 9,
        "warn_message": "CRITICAL: Setting uGridsToLoad above 9 will cause Skyrim save files to bloat, corrupt, or crash the game engine. Values below 5 are unstable."
    },
    "ivsyncpresentinterval": {
        "label": "VSync Interval (Bethesda)",
        "description": "VSync toggle. Limits FPS to monitor refresh rate (1 = On, 0 = Off).",
        "options": ["0", "1"],
        "warn_message": "WARNING: Disabling VSync (0) in Bethesda games unlocks the framerate, which can cause in-game physics to break (objects flying, speedups) unless high-FPS physics mods are installed."
    },
    "ipresentinterval": {
        "label": "VSync Interval",
        "description": "VSync toggle. Limits FPS to monitor refresh rate (1 = On, 0 = Off).",
        "options": ["0", "1"],
        "warn_message": "WARNING: Disabling VSync (0) unlocks the framerate. In older game engines (like Creation Engine), this can cause severe physics glitches."
    },
    "bvsync": {
        "label": "VSync (bVSync)",
        "description": "VSync toggle. Limits FPS to monitor refresh rate (1 = On, 0 = Off).",
        "options": ["0", "1"],
        "warn_message": "WARNING: Disabling VSync unlocks the framerate. May cause screen tearing or physics glitches in older engines."
    },
    "shadowmapresolution": {
        "label": "Shadow Map Resolution",
        "description": "Resolution of rendering shadows (higher values = sharper shadows).",
        "min": 512,
        "max": 8192,
        "warn_message": "PERFORMANCE: Shadow resolutions above 8192 require excessive VRAM and can cause severe FPS drops. Below 512, shadows are extremely blocky."
    },
    "ishadowmapresolution": {
        "label": "Shadow Map Resolution",
        "description": "Resolution of rendering shadows (higher values = sharper shadows).",
        "min": 512,
        "max": 8192,
        "warn_message": "PERFORMANCE: Shadow resolutions above 8192 require excessive VRAM and can cause severe FPS drops. Below 512, shadows are extremely blocky."
    },
    "fmaxfps": {
        "label": "Max FPS Limit",
        "description": "Caps the rendering framerate.",
        "min": 30,
        "max": 360,
        "warn_message": "LIMIT: Setting the FPS cap above 360 can cause game engine updates to run too fast or cause system coil whine. Below 30, gameplay will be very laggy."
    },
    "maxfps": {
        "label": "Max FPS Limit",
        "description": "Caps the rendering framerate.",
        "min": 30,
        "max": 360,
        "warn_message": "LIMIT: Setting the FPS cap above 360 can cause game engine updates to run too fast or cause system coil whine. Below 30, gameplay will be very laggy."
    },
    "frameratelimit": {
        "label": "Frame Rate Limit",
        "description": "Caps the rendering framerate.",
        "min": 30,
        "max": 360,
        "warn_message": "LIMIT: Setting the FPS limit above 360 can cause engine timing bugs. Below 30, gameplay will be very laggy."
    },
    "fgamma": {
        "label": "Gamma Scale",
        "description": "Adjusts brightness levels.",
        "min": 0.5,
        "max": 2.5,
        "warn_message": "DISPLAY: Gamma values below 0.5 or above 2.5 can make the screen too dark or too washed out to see."
    }
}

# Regex keywords to categorize arbitrary config keys for the Graphics Tuning view
GRAPHICS_CATEGORIES = {
    "Shadows & Light": [
        r"shadow", r"light", r"bloom", r"ssao", r"raytracing", r"rtx", 
        r"ambientocclusion", r"illumination", r"sun", r"volumetric", r"hdr",
        r"lensflare", r"godray", r"shaft"
    ],
    "Textures & Details": [
        r"texture", r"lod", r"distance", r"detail", r"water", r"grass", 
        r"foil", r"tree", r"particle", r"mesh", r"viewdist", r"drawdist", 
        r"gridstoload", r"terrain", r"decals", r"drawdistance"
    ],
    "Post-Process & AA": [
        r"antialiasing", r"blur", r"dof", r"depthoffield", r"dlss", 
        r"fsr", r"xess", r"postprocess", r"sharpening", r"upscale", 
        r"aa_", r"fxaa", r"msaa", r"taa", r"motionblur"
    ],
    "FPS & Display": [
        r"fps", r"framerate", r"vsync", r"presentinterval", r"maxfps", 
        r"refresh", r"targetfps", r"cap", r"present_interval", r"sync",
        r"fullscreen", r"borderless", r"resolution", r"aspect", r"width", r"height"
    ]
}

class ConfigValidator:
    """
    Validates config values to prevent crashes and classifies
    INI keys into graphics-specific categories dynamically.
    """

    @staticmethod
    def get_friendly_label(key: str) -> str:
        """Converts key names into friendly Space Separated words (e.g. bFullScreen -> Full Screen)."""
        clean = key
        # Remove common type prefixes like b, i, f, s, u
        if re.match(r"^[bifsu][A-Z]", clean):
            clean = clean[1:]
            
        # Split CamelCase or snake_case
        clean = re.sub(r"([a-z])([A-Z])", r"\1 \2", clean)
        clean = clean.replace("_", " ")
        # Title case
        return clean.strip().title()

    @classmethod
    def get_key_metadata(cls, key: str) -> dict:
        """Retrieves rule metadata for a given key, matching case-insensitively."""
        low_key = key.lower()
        if low_key in VALIDATION_RULES:
            return VALIDATION_RULES[low_key].copy()
            
        # Dynamic generated metadata
        meta = {
            "label": cls.get_friendly_label(key),
            "description": ""
        }
        
        # Describe based on prefixes
        prefix_desc = ""
        clean_name = key
        if re.match(r"^[bifsu][A-Z]", key):
            prefix = key[0]
            clean_name = key[1:]
            if prefix == 'b':
                prefix_desc = "Toggle setting (boolean: True/False or 1/0)."
            elif prefix == 'i':
                prefix_desc = "Integer numeric setting."
            elif prefix == 'f':
                prefix_desc = "Floating-point numeric scale or multiplier."
            elif prefix == 's':
                prefix_desc = "String/text configuration option."
            elif prefix == 'u':
                prefix_desc = "Unsigned integer setting."
                
        # Describe based on keywords
        keyword_descriptions = {
            "vsync": "Locks frame rate to screen refresh rate to eliminate horizontal screen tearing.",
            "motionblur": "Applies blur to screen movement. Disabling this improves visibility and saves performance.",
            "depthoffield": "Blurs out-of-focus background objects. Turn off to increase overall image sharpness.",
            "dof": "Blurs out-of-focus background objects. Turn off to increase overall image sharpness.",
            "fov": "Field of View: Controls how wide the player's viewing angle is (higher values show more of the screen).",
            "shadow": "Determines the resolution, rendering quality, or draw distance of shadows.",
            "antialiasing": "Smooths jagged lines on edges of geometry. Turning this down or off increases FPS significantly.",
            "dlss": "NVIDIA DLSS upscaling: Renders at lower resolution and upscales using AI to boost performance.",
            "fsr": "AMD FSR upscaling: Spatial/temporal upscaling to boost performance at minor visual cost.",
            "xess": "Intel XeSS upscaling: Reconstructs details to improve performance.",
            "upscale": "Renders game at lower internal resolution and scales up to match display size for higher FPS.",
            "lod": "Level of Detail: Controls geometry quality of distant objects. Higher values reduce model pop-in.",
            "drawdistance": "Draw Distance: Controls how far away models and assets are rendered before disappearing.",
            "texture": "Controls resolution of surface images. High settings require more GPU VRAM.",
            "anisotropy": "Anisotropic filtering: Controls texture clarity when viewed at sharp angles.",
            "reflection": "Controls the resolution and precision of reflections on reflective surfaces.",
            "ambientocclusion": "Ambient Occlusion: Simulates realistic shadowing in cracks, corners, and contact points.",
            "ssao": "Screen Space Ambient Occlusion: Simulates realistic shadowing in contact points.",
            "hbao": "Horizon Based Ambient Occlusion: High-quality shadowing in contact points.",
            "volumetric": "Volumetric lighting: Simulates light scattering through fog, air, or dust (sun rays).",
            "godrays": "God Rays: Renders volumetric sun rays passing through gaps.",
            "bloom": "Applies a glowing effect to bright lights. Turning it off can improve contrast.",
            "refraction": "Enables light refraction through glass or water surfaces.",
            "decal": "Controls persistent marks like bullet holes or blood splatters on surfaces.",
            "particle": "Controls count and detail of particles like sparks, smoke, and embers.",
            "foliage": "Controls density and quality of grass, weeds, and bushes.",
            "tessellation": "Tessellation: Adds structural detail and depth to flat surfaces (like bricks or rocky ground).",
            "water": "Controls quality, physics, and waves of water surfaces.",
            "grass": "Controls the rendering distance and density of grass."
        }
        
        found_kw = []
        for kw, kw_desc in keyword_descriptions.items():
            if kw in low_key:
                found_kw.append(kw_desc)
                
        if found_kw:
            meta["description"] = " ".join(found_kw)
            if prefix_desc:
                meta["description"] += f" ({prefix_desc})"
        else:
            meta["description"] = prefix_desc if prefix_desc else f"General configuration setting for '{meta['label']}'."
            
        return meta

    @classmethod
    def validate_value(cls, key: str, value: str) -> str:
        """
        Validates value and returns a warning message string if it is unsafe.
        Returns empty string if valid.
        """
        meta = cls.get_key_metadata(key)
        if not meta:
            # General generic checks (prevent completely invalid inputs)
            # Empty is allowed, but spaces might not be
            return ""
            
        val_str = str(value).strip()
        if not val_str:
            return ""
            
        # Check predefined options
        if "options" in meta:
            if val_str not in meta["options"]:
                return f"Recommended values are: {', '.join(meta['options'])}"
                
        # Check numeric min/max limits
        if "min" in meta or "max" in meta:
            try:
                val_num = float(val_str)
                min_val = meta.get("min")
                max_val = meta.get("max")
                
                if min_val is not None and val_num < min_val:
                    return meta["warn_message"]
                if max_val is not None and val_num > max_val:
                    return meta["warn_message"]
            except ValueError:
                return "Invalid: Value must be a number."
                
        return ""

    @classmethod
    def classify_key(cls, key: str) -> str:
        """
        Matches a key against graphics keywords and returns the category name.
        Returns None if key is not related to graphics/display.
        """
        low_key = key.lower()
        for category, patterns in GRAPHICS_CATEGORIES.items():
            for pattern in patterns:
                if re.search(pattern, low_key):
                    return category
        return None
