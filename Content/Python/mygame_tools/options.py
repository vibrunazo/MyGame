"""The options: the screen the main menu's and the pause menu's Options button opens (WBP_Options, UOptionsMenu), and what
its volumes turn (UVolumeOptions): a sound class for the music, one for every other sound (the project's default class, in
Config/DefaultEngine.ini, so a new sound needs nothing) and the mix that holds the two volumes (the default base mix). A
new piece of music needs its cue in `MUSIC`. Run `build()` in the editor, no PIE running, to write the assets again; they
are committed, this script is how they were made."""
import unreal

AUDIO, UI = "/Game/Audio", "/Game/UI"
MUSIC = ["/Game/Audio/Music/I_m_Gonna_Be_More_Than_This_Cue", "/Game/Audio/Music/Night_Drive_Chase_Cue"]
GAME_INSTANCE = "/Game/Blueprints/BP_MyGI"
MUSIC_SAMPLE, EFFECTS_SAMPLE = MUSIC[0], "/Game/Audio/punch01_Cue"
GOLD, DARK = unreal.LinearColor(1.0, 0.737910, 0.181164, 1.0), unreal.LinearColor(0.01, 0.013, 0.02, 1.0)
CLEAR = unreal.LinearColor(0.0, 0.0, 0.0, 0.0)
ROW, BAR, THUMB = (460.0, 56.0), 14.0, (20.0, 40.0)  # a slider's size, tall enough for a thumb; its bar's height; its handle's
SLOT = ("padding", "size", "horizontal_alignment", "vertical_alignment")

_eal, _bel = unreal.EditorAssetLibrary, unreal.BlueprintEditorLibrary


def _save(asset):
    if not _eal.save_loaded_asset(asset, False):
        raise RuntimeError(f"{asset.get_path_name()} wasn't saved")


def _asset(name, folder, cls, factory):
    path = f"{folder}/{name}"
    return unreal.load_asset(path) if _eal.does_asset_exist(path) else unreal.AssetToolsHelpers.get_asset_tools().create_asset(name, folder, cls, factory)


def build_sounds():
    music = _asset("SC_Music", AUDIO, unreal.SoundClass, unreal.SoundClassFactory())
    effects = _asset("SC_Effects", AUDIO, unreal.SoundClass, unreal.SoundClassFactory())
    mix = _asset("SMix_Volumes", AUDIO, unreal.SoundMix, unreal.SoundMixFactory())
    for path in MUSIC:
        cue = unreal.load_asset(path)
        cue.set_editor_property("sound_class_object", music)
        # with the volume at 0 it goes on, unheard, so turning it up again finds it where it would be
        cue.set_editor_property("virtualization_mode", unreal.VirtualizationMode.PLAY_WHEN_SILENT)
        _save(cue)
    game = unreal.load_asset(GAME_INSTANCE)
    defaults = unreal.get_default_object(game.generated_class())
    for prop, asset in (("music_class", music), ("effects_class", effects), ("volume_mix", mix)):
        _save(asset)
        defaults.set_editor_property(prop, asset)
    _bel.compile_blueprint(game)
    _save(game)


class _Tree:
    """A widget Blueprint's tree, to add widgets to."""

    def __init__(self, path):
        self.bp = unreal.load_asset(path)
        self.lib = unreal.EditorUtilityLibrary

    def find(self, name):
        return self.lib.find_source_widget_by_name(self.bp, name)

    def add(self, cls, name, parent, like=None, slot=(), **props):
        """A widget under `parent` (the root for None), with `like`'s look, its slot's `slot` and its own `props` set."""
        widget = self.lib.add_source_widget(self.bp, cls, name, parent or "")
        if not widget:
            raise RuntimeError(f"{name} wasn't added to {self.bp.get_name()}")
        for prop in LIKE.get(type(like), ()):
            widget.set_editor_property(prop, like.get_editor_property(prop))
        for prop in BOX if isinstance(like, unreal.SizeBox) else ():
            if like.get_editor_property(prop):  # the function also ticks the size's own box
                getattr(widget, f"set_{prop}")(like.get_editor_property(prop))
        if like:
            copy_slot(widget, like)
        for prop, value in props.items():
            widget.set_editor_property(prop, value)
        for prop, value in dict(slot).items():
            widget.get_editor_property("slot").set_editor_property(prop, value)
        return widget

    def save(self):
        if not unreal.get_editor_subsystem(unreal.WidgetBlueprintEditorSubsystem).compile_widget_blueprint(self.bp):
            raise RuntimeError(f"{self.bp.get_name()} doesn't compile")
        _save(self.bp)


BUTTON = ("widget_style", "color_and_opacity", "background_color", "click_method", "touch_method", "press_method", "is_focusable")
TEXT = ("font", "color_and_opacity", "shadow_offset", "shadow_color_and_opacity", "justification")
BOX = ("width_override", "height_override", "min_desired_width", "min_desired_height", "max_desired_width", "max_desired_height")
LIKE = {unreal.TextBlock: TEXT, unreal.Button: BUTTON, unreal.BackgroundBlur: ("blur_strength",)}


def copy_slot(to, frm):
    for prop in SLOT:
        try:
            to.get_editor_property("slot").set_editor_property(prop, frm.get_editor_property("slot").get_editor_property(prop))
        except Exception:  # not every kind of slot has them all
            pass


def add_button(tree, panel, before, like):
    """An Options button in the menu's `panel`, above the widget `before` and like the button `like`."""
    for name in ("OptionsBox", "OptionsButton"):  # made again
        if tree.find(name):
            unreal.get_editor_subsystem(unreal.WidgetBlueprintEditorSubsystem).remove_widget(tree.bp, tree.find(name))
    button_like, text_like = tree.find(like + "Button"), tree.find(like + "Text")
    LIKE.setdefault(type(button_like), BUTTON)
    box_like = button_like.get_parent()
    parent = panel
    if isinstance(box_like, unreal.SizeBox):
        tree.add(unreal.SizeBox, "OptionsBox", panel, box_like)
        parent = "OptionsBox"
    tree.add(button_like.get_class(), "OptionsButton", parent, button_like)
    tree.add(unreal.TextBlock, "OptionsText", "OptionsButton", text_like, text="Options")
    box = tree.find(panel)
    kids = [box.get_child_at(i) for i in range(box.get_children_count())]
    for kid in kids[[k.get_name() for k in kids].index(before):-1]:  # the ones below it, after it again
        slot = {p: kid.get_editor_property("slot").get_editor_property(p) for p in SLOT}
        box.remove_child(kid)
        new = box.add_child_to_vertical_box(kid)
        for prop, value in slot.items():
            new.set_editor_property(prop, value)


def _brush(color, size=(1.0, 1.0), radius=0.0):
    brush = unreal.SlateBrush()
    brush.set_editor_property("draw_as", unreal.SlateBrushDrawType.ROUNDED_BOX if radius else unreal.SlateBrushDrawType.BOX if color.a else unreal.SlateBrushDrawType.NO_DRAW_TYPE)
    brush.set_editor_property("tint_color", unreal.SlateColor(color))
    brush.set_editor_property("image_size", unreal.DeprecateSlateVector2D(*size))
    if radius:
        outline = unreal.SlateBrushOutlineSettings()
        outline.set_editor_property("corner_radii", unreal.Vector4(radius, radius, radius, radius))
        outline.set_editor_property("rounding_type", unreal.SlateBrushRoundingType.FIXED_RADIUS)
        brush.set_editor_property("outline_settings", outline)
    return brush


def _row(tree, name, label, like):
    """One volume: its label, the slider over the bar it fills, and the percentage."""
    pad, center = unreal.Margin(10.0, 10.0, 10.0, 10.0), unreal.VerticalAlignment.V_ALIGN_CENTER
    row = tree.add(unreal.HorizontalBox, f"{name}Row", "Rows")
    row.get_editor_property("slot").set_editor_property("horizontal_alignment", unreal.HorizontalAlignment.H_ALIGN_CENTER)
    box = tree.add(unreal.SizeBox, f"{name}LabelBox", f"{name}Row", slot=dict(padding=pad, vertical_alignment=center))
    box.set_width_override(230.0)
    tree.add(unreal.TextBlock, f"{name}Label", f"{name}LabelBox", like, text=label, justification=unreal.TextJustify.RIGHT)
    box = tree.add(unreal.SizeBox, f"{name}Box", f"{name}Row", slot=dict(padding=pad, vertical_alignment=center))
    box.set_width_override(ROW[0])
    box.set_height_override(ROW[1])
    tree.add(unreal.Overlay, f"{name}Bar", f"{name}Box")
    fill = tree.add(unreal.SizeBox, f"{name}FillBox", f"{name}Bar", slot=dict(horizontal_alignment=unreal.HorizontalAlignment.H_ALIGN_FILL, vertical_alignment=center))
    fill.set_height_override(BAR)
    style = unreal.ProgressBarStyle()
    style.set_editor_property("background_image", _brush(unreal.LinearColor(0.06, 0.07, 0.1, 1.0), radius=BAR / 2))
    style.set_editor_property("fill_image", _brush(unreal.LinearColor(1.0, 1.0, 1.0, 1.0), radius=BAR / 2))
    tree.add(unreal.ProgressBar, f"{name}Fill", f"{name}FillBox", widget_style=style, fill_color_and_opacity=GOLD, percent=1.0)
    style = unreal.SliderStyle()
    for state in ("normal", "hovered", "disabled"):
        style.set_editor_property(f"{state}_bar_image", _brush(CLEAR))
        style.set_editor_property(f"{state}_thumb_image", _brush(unreal.LinearColor(1.0, 1.0, 1.0, 1.0), THUMB, 6.0))
    style.set_editor_property("bar_thickness", BAR)
    fill = dict(horizontal_alignment=unreal.HorizontalAlignment.H_ALIGN_FILL, vertical_alignment=unreal.VerticalAlignment.V_ALIGN_FILL)
    # left and right change it as soon as it has the focus, a tenth at a time; up and down go on to the next
    tree.add(unreal.Slider, f"{name}Slider", f"{name}Bar", slot=fill, widget_style=style, value=1.0, step_size=0.1, requires_controller_lock=False, is_focusable=True)
    box = tree.add(unreal.SizeBox, f"{name}TextBox", f"{name}Row", slot=dict(padding=pad, vertical_alignment=center))
    box.set_width_override(90.0)
    tree.add(unreal.TextBlock, f"{name}Text", f"{name}TextBox", like, text="100%")


def build_screen():
    path = f"{UI}/WBP_Options"
    if _eal.does_asset_exist(path):
        tree = _Tree(path)
        unreal.get_editor_subsystem(unreal.WidgetBlueprintEditorSubsystem).remove_widget(tree.bp, tree.find("Root"))
    else:
        unreal.get_editor_subsystem(unreal.WidgetBlueprintEditorSubsystem).create_widget_blueprint(UI, "WBP_Options", unreal.load_class(None, "/Script/MyGame.OptionsMenu"))
        tree = _Tree(path)
    pause = _Tree(f"{UI}/WBP_PauseMenu")
    whole = unreal.AnchorData(unreal.Margin(0.0, 0.0, 0.0, 0.0), unreal.Anchors(unreal.Vector2D(0.0, 0.0), unreal.Vector2D(1.0, 1.0)))
    middle = unreal.AnchorData(unreal.Margin(0.0, 0.0, 0.0, 0.0), unreal.Anchors(unreal.Vector2D(0.5, 0.5), unreal.Vector2D(0.5, 0.5)), unreal.Vector2D(0.5, 0.5))
    tree.add(unreal.CanvasPanel, "Root", None)
    tree.add(unreal.BackgroundBlur, "Blur", "Root", pause.find("BackgroundBlur_0"), slot=dict(layout_data=whole))
    # the main menu is white behind it
    tree.add(unreal.Border, "Shade", "Root", slot=dict(layout_data=whole), background=_brush(unreal.LinearColor(1.0, 1.0, 1.0, 1.0)),
             brush_color=unreal.LinearColor(DARK.r, DARK.g, DARK.b, 0.75))
    tree.add(unreal.VerticalBox, "Rows", "Root", slot=dict(layout_data=middle, auto_size=True))
    tree.add(unreal.TextBlock, "Title", "Rows", pause.find("TextBlock"), text="Options")
    title = tree.find("Title").get_editor_property("slot")
    title.set_editor_property("horizontal_alignment", unreal.HorizontalAlignment.H_ALIGN_CENTER)
    title.set_editor_property("padding", unreal.Margin(10.0, 10.0, 10.0, 40.0))
    _row(tree, "Music", "Music", pause.find("NewGameText"))
    _row(tree, "Effects", "Sound effects", pause.find("NewGameText"))
    like = pause.find("NewGameButton")
    LIKE.setdefault(type(like), BUTTON)
    tree.add(unreal.SizeBox, "BackBox", "Rows", like.get_parent())
    tree.find("BackBox").get_editor_property("slot").set_editor_property("padding", unreal.Margin(10.0, 40.0, 10.0, 10.0))
    tree.add(like.get_class(), "BackButton", "BackBox", like)
    tree.add(unreal.TextBlock, "BackText", "BackButton", pause.find("NewGameText"), text="Back")
    tree.save()
    defaults = unreal.get_default_object(tree.bp.generated_class())
    defaults.set_editor_property("music_sample", unreal.load_asset(MUSIC_SAMPLE))
    defaults.set_editor_property("effects_sample", unreal.load_asset(EFFECTS_SAMPLE))
    defaults.set_editor_property("is_focusable", True)  # a click beside a slider leaves the keys with the screen
    tree.save()
    return tree.bp


def build():
    build_sounds()
    screen = build_screen()
    for menu, panel, before in (("WBP_MainMenu", "VerticalBox_90", "ExitButton"), ("WBP_PauseMenu", "VerticalBox_90", "SizeBox_3")):
        tree = _Tree(f"{UI}/{menu}")
        add_button(tree, panel, before, "NewGame")
        tree.save()
        unreal.get_default_object(tree.bp.generated_class()).set_editor_property("options", screen.generated_class())
        tree.save()
    return dict(screen=screen.get_path_name(), music=len(MUSIC))
