import QtQuick
import Quickshell
import Quickshell.Io
import qs.Commons
import qs.Commons as Commons
import qs.Ui

// RGB Sync: bar dot in the current PC RGB color; the panel toggles "follow
// theme", applies one of the theme's palette colors, turns RGB off, or syncs
// back to the theme. All hardware work is done by rgb_sync.py / kraken_lcd.py
// in syncDir; this widget only reads its state file and runs those scripts.
Panel {
  id: root
  moduleName: "grejh0t.rgb-sync"
  ipcTarget: "grejh0t.rgb-sync"

  Commons.Translations { id: strings; directory: Qt.resolvedUrl("i18n") }

  readonly property string home: Quickshell.env("HOME") || ""
  readonly property string syncDir: {
    var dir = String(setting("syncDir", "~/L-Connect3-RE"))
    return dir.indexOf("~/") === 0 ? home + dir.slice(1) : dir
  }
  readonly property string python: syncDir + "/.venv/bin/python"

  // State written atomically by rgb_sync.py after every change.
  property bool follow: true
  property string currentColor: ""
  property string themeName: ""
  property var palette: []

  property bool busy: false
  property bool failed: false
  property int cursor: -1          // 0 = follow toggle, 1..n = swatches, then off, resync

  readonly property int swatchCount: palette.length
  readonly property int offIndex: swatchCount + 1
  readonly property int resyncIndex: swatchCount + 2

  function isHex(value) { return /^#[0-9a-f]{6}$/.test(String(value)) }

  function parseState(raw) {
    try {
      var s = JSON.parse(raw || "{}") || {}
      root.follow = s.follow !== false
      root.currentColor = isHex(s.color) ? s.color : ""
      if (typeof s.theme === "string") root.themeName = s.theme.slice(0, 64)
    } catch (e) {}
  }

  function parseStatus(raw) {
    try {
      var s = JSON.parse(raw || "{}") || {}
      var list = []
      var source = Array.isArray(s.palette) ? s.palette.slice(0, 12) : []
      for (var i = 0; i < source.length; i++) {
        var p = source[i] || {}
        if (isHex(p.led)) list.push({ name: String(p.name || "").slice(0, 16), led: p.led, theme: isHex(p.theme) ? p.theme : p.led })
      }
      root.palette = list
      root.parseState(raw)
    } catch (e) {}
  }

  // args: extra argv for rgb_sync.py; withLcd: also refresh the Kraken LCD after.
  function run(args, withLcd) {
    if (root.busy) return
    root.busy = true
    root.failed = false
    rgbProc.lcdAfter = withLcd === true
    rgbProc.command = [root.python, root.syncDir + "/rgb_sync.py"].concat(args)
    rgbProc.running = true
  }

  function applyColor(hex) { if (isHex(hex)) run([hex.slice(1)], false) }
  function turnOff() { run(["off"], false) }
  function resync() { run([], true) }
  function setFollow(on) { run(["--follow", on ? "on" : "off"], on) }

  function activate(index) {
    if (index === 0) setFollow(!root.follow)
    else if (index >= 1 && index <= swatchCount) applyColor(palette[index - 1].led)
    else if (index === offIndex) turnOff()
    else if (index === resyncIndex) resync()
  }

  function moveCursor(delta) {
    var count = resyncIndex + 1
    root.cursor = root.cursor < 0 ? 0 : (root.cursor + delta + count) % count
  }

  onOpenedChanged: {
    if (opened) {
      root.cursor = -1
      if (!statusProc.running) statusProc.running = true
    }
  }

  FileView {
    id: stateFile
    path: root.home + "/.local/state/rgb-sync/state.json"
    watchChanges: true
    printErrors: false
    onFileChanged: reload()
    onLoaded: root.parseState(text())
  }

  Process {
    id: statusProc
    command: [root.python, root.syncDir + "/rgb_sync.py", "--status"]
    stdout: StdioCollector { waitForEnd: true; onStreamFinished: root.parseStatus(text) }
  }

  Process {
    id: rgbProc
    property bool lcdAfter: false
    onExited: function(exitCode) {
      if (exitCode !== 0) root.failed = true
      if (lcdAfter && exitCode === 0) {
        lcdProc.running = true
        return
      }
      root.busy = false
      statusProc.running = true
    }
  }

  Process {
    id: lcdProc
    command: [root.python, root.syncDir + "/kraken_lcd.py", "apply"]
    onExited: function(exitCode) {
      if (exitCode !== 0) root.failed = true
      root.busy = false
      statusProc.running = true
    }
  }

  // ---------- Bar: LED-strip glyph, same Material Design set as the other bar icons ----------
  BarIconButton {
    id: button
    anchors.fill: parent
    bar: root.bar
    tooltipText: ""
    // nf-md-led_strip_variant / nf-md-led_strip_variant_off
    text: root.currentColor === "#000000" ? "\u{f1052}" : "\u{f1051}"
    onPressed: function(b) { root.toggle() }
  }

  implicitWidth: button.implicitWidth
  implicitHeight: button.implicitHeight

  // ---------- Panel ----------
  KeyboardPanel {
    id: panel
    anchorItem: button
    owner: root
    bar: root.bar
    open: root.opened
    focusTarget: panel.loadedContent
    contentWidth: panel.fittedContentWidth(Style.space(340))
    contentHeight: panel.fittedContentHeight(panel.loadedContentHeight)

    content: PanelKeyCatcher {
      anchors.fill: parent
      implicitHeight: column.implicitHeight
      onMoveRequested: function(dx, dy) { root.moveCursor(dx !== 0 ? dx : dy) }
      onActivateRequested: if (root.cursor >= 0) root.activate(root.cursor)
      onCloseRequested: root.close()
      onTabRequested: function(direction) { root.switchPanel(direction) }

      Column {
        id: column
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.top: parent.top
        spacing: Style.space(14)

        // Hero: big dot + title + theme name
        Row {
          width: parent.width
          spacing: Style.space(14)

          Rectangle {
            width: Style.font.display
            height: width
            radius: width / 2
            anchors.verticalCenter: parent.verticalCenter
            color: root.currentColor === "" || root.currentColor === "#000000" ? "transparent" : root.currentColor
            border.width: color === "transparent" ? 2 : 0
            border.color: root.bar.foreground
            Behavior on color { ColorAnimation { duration: Style.duration(200) } }
          }

          Column {
            anchors.verticalCenter: parent.verticalCenter
            spacing: Style.space(2)
            PlainText {
              text: strings.t("title")
              font.pixelSize: Style.font.title
              font.bold: true
            }
            PlainText {
              text: root.busy ? strings.t("busy").toUpperCase()
                  : (root.themeName !== "" ? strings.t("theme").arg(root.themeName).toUpperCase() : "")
              color: Qt.darker(root.bar.foreground, 1.4)
              font.pixelSize: Style.font.caption
              font.bold: true
              font.letterSpacing: 1.2
            }
          }
        }

        Toggle {
          width: parent.width
          label: strings.t("follow")
          description: strings.t("followDescription")
          checked: root.follow
          foreground: root.bar.foreground
          fontFamily: root.bar.fontFamily
          hasCursor: root.cursor === 0
          onClicked: root.setFollow(!root.follow)
          onHovered: function(h) { if (h) root.cursor = 0 }
        }

        PanelSeparator { foreground: root.bar.foreground }

        PanelSectionHeader {
          text: strings.t("colors")
          foreground: root.bar.foreground
          fontFamily: root.bar.fontFamily
        }

        Flow {
          width: parent.width
          spacing: Style.space(10)

          Repeater {
            model: root.palette
            Rectangle {
              required property var modelData
              required property int index
              readonly property bool current: root.currentColor === modelData.led
              readonly property bool hot: root.cursor === index + 1 || mouse.containsMouse
              width: Style.space(30)
              height: width
              radius: width / 2
              color: modelData.led
              border.width: current || hot ? Math.max(2, Style.normalBorderWidth + 1) : 0
              border.color: root.bar.foreground
              scale: hot ? 1.08 : 1
              Behavior on scale { NumberAnimation { duration: Style.duration(120); easing.type: Easing.OutCubic } }

              MouseArea {
                id: mouse
                anchors.fill: parent
                hoverEnabled: true
                cursorShape: Qt.PointingHandCursor
                onEntered: root.cursor = index + 1
                onClicked: root.applyColor(modelData.led)
              }
            }
          }
        }

        Row {
          id: actions
          width: parent.width
          spacing: Style.space(6)
          readonly property real cellWidth: (width - spacing) / 2

          Button {
            width: actions.cellWidth
            text: strings.t("off")
            iconText: "󰌶"
            foreground: root.bar.foreground
            fontFamily: root.bar.fontFamily
            bordered: true
            active: root.currentColor === "#000000"
            hasCursor: root.cursor === root.offIndex
            onClicked: root.turnOff()
            onHovered: function(h) { if (h) root.cursor = root.offIndex }
          }

          Button {
            width: actions.cellWidth
            text: strings.t("resync")
            iconText: "󰑐"
            iconSpinning: root.busy
            foreground: root.bar.foreground
            fontFamily: root.bar.fontFamily
            bordered: true
            hasCursor: root.cursor === root.resyncIndex
            onClicked: root.resync()
            onHovered: function(h) { if (h) root.cursor = root.resyncIndex }
          }
        }

        PlainText {
          visible: root.failed
          width: parent.width
          wrapMode: Text.Wrap
          text: strings.t("failed")
          color: Commons.Color.urgent
          font.pixelSize: Style.font.caption
        }
      }
    }
  }

  component PlainText: Text {
    textFormat: Text.PlainText
    color: root.bar.foreground
    font.family: root.bar.fontFamily
    font.pixelSize: Style.font.bodySmall
  }
}
