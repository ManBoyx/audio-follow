// Script KWin : signale à audio-follow la position / l'état / l'écran de chaque fenêtre.
// "hidden" = réduite, sur un autre bureau, ou presque entièrement recouverte par une autre fenêtre (alt-tab...).
var last = {};

function onCurrentDesktop(w) {
    if (w.onAllDesktops || !w.desktops || w.desktops.length === 0) return true;
    for (var i = 0; i < w.desktops.length; i++)
        if (w.desktops[i] === workspace.currentDesktop) return true;
    return false;
}

function covered(w) {
    var g = w.frameGeometry, area = g.width * g.height;
    if (area <= 0) return false;
    var order = workspace.stackingOrder, i = -1;
    for (var k = 0; k < order.length; k++) if (order[k] === w) { i = k; break; }
    if (i < 0) return false;
    for (var j = i + 1; j < order.length; j++) {
        var o = order[j];
        if (!o.normalWindow || o.minimized || !onCurrentDesktop(o)) continue;
        var og = o.frameGeometry;
        var ix = Math.max(0, Math.min(g.x + g.width, og.x + og.width) - Math.max(g.x, og.x));
        var iy = Math.max(0, Math.min(g.y + g.height, og.y + og.height) - Math.max(g.y, og.y));
        if (ix * iy >= 0.85 * area) return true;
    }
    return false;
}

function report(w) { try { report2(w); } catch (e) { } }
function report2(w) {
    if (!w || !w.normalWindow || !w.pid || w.pid <= 0 || !w.output) return;
    var g = w.frameGeometry, og = w.output.geometry;
    var cx = ((g.x + g.width / 2) - og.x) / og.width;
    var cy = ((g.y + g.height / 2) - og.y) / og.height;
    var hidden = !!w.minimized || !onCurrentDesktop(w) || covered(w);
    var key = cx.toFixed(3) + "|" + cy.toFixed(3) + "|" + hidden + "|" + w.output.name;
    var id = String(w.internalId);
    if (last[id] === key) return;
    last[id] = key;
    callDBus("org.audiofollow", "/", "org.audiofollow.Watch", "Window",
             w.pid, String(w.resourceClass), cx, cy, hidden, String(w.output.name));
}

function reportAll() { workspace.windowList().forEach(report); }

function hook(w) {
    if (!w || !w.normalWindow) return;
    w.frameGeometryChanged.connect(function () { report(w); });
    w.outputChanged.connect(function () { report(w); });
    on(w.minimizedChanged, reportAll);
    on(w.desktopsChanged, reportAll);
    report(w);
}

function on(sig, fn) { if (sig && sig.connect) sig.connect(fn); }

workspace.windowList().forEach(hook);
on(workspace.windowAdded, function (w) { hook(w); reportAll(); });
on(workspace.windowRemoved, reportAll);
on(workspace.windowActivated, reportAll);
on(workspace.stackingOrderChanged, reportAll);
on(workspace.currentDesktopChanged, reportAll);
