// Place le panneau « audio-follow-menu » en haut à droite de l'écran (sous le panneau Plasma s'il est en haut).
function place(w) {
    if (!w || w.caption !== "audio-follow-menu") return;
    var area = workspace.clientArea(KWin.PlacementArea, w);
    w.frameGeometry = { x: area.x + area.width - w.width - 10, y: area.y + 8, width: w.width, height: w.height };
    w.keepAbove = true;
}
workspace.windowList().forEach(place);
workspace.windowAdded.connect(function (w) {
    place(w);
    w.captionChanged.connect(function () { place(w); });
});
