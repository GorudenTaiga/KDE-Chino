import QtQuick
import QtQuick.Layouts
import Qt5Compat.GraphicalEffects
import org.kde.plasma.core as PlasmaCore
import org.kde.plasma.plasmoid
import org.kde.plasma.private.mpris as Mpris

PlasmoidItem {
    id: root

    preferredRepresentation: fullRepresentation
    Plasmoid.backgroundHints: PlasmaCore.Types.NoBackground

    property int currentIndex: 0
    readonly property var imageList: {
        var raw = plasmoid.configuration.imagePaths || ""
        var parts = raw.split(";").map(function(s) { return s.trim() }).filter(function(s) { return s.length > 0 })
        return parts
    }

    onImageListChanged: currentIndex = 0  // gambar yang baru dipasang ada di urutan pertama

    Loader {
        id: mprisLoader
        active: !!plasmoid.configuration.followMedia
        sourceComponent: Component {
            Mpris.Mpris2Model {}
        }
    }

    readonly property var activePlayer: mprisLoader.item ? mprisLoader.item.currentPlayer : null
    readonly property bool isMediaPlaying: !!(
        plasmoid.configuration.followMedia
        && activePlayer
        && activePlayer.playbackStatus === Mpris.PlaybackStatus.Playing
        && activePlayer.artUrl
        && String(activePlayer.artUrl).length > 0
    )

    readonly property string activeImage: isMediaPlaying
        ? String(activePlayer.artUrl)
        : (imageList.length > 0 ? imageList[currentIndex % imageList.length] : "")

    readonly property string fitMode: plasmoid.configuration.fitMode || "auto"
    readonly property bool useFit: !root.isMediaPlaying && (
        fitMode === "fit" || (fitMode === "auto" && activeImage.indexOf("/Chino-Sprites/") !== -1)
    )

    readonly property string activeCaption: {
        if (isMediaPlaying) {
            const t = activePlayer.track || "Now Playing"
            const a = activePlayer.artist || ""
            return "♪ " + (a ? (t + " — " + a) : t)
        }
        return plasmoid.configuration.caption || "Chino Kafuu"
    }

    fullRepresentation: Item {
        id: cardRoot
        implicitWidth: 200
        implicitHeight: 230
        rotation: plasmoid.configuration.cardRotation

        Item {
            id: canvas
            anchors.fill: parent
            anchors.margins: -16  // ruang untuk bayangan
            // Kartu digambar sekali ke FBO halus seukuran kartu agar rotasi rapi tanpa membebani VRAM 4x.
            layer.enabled: true
            layer.smooth: true

            DropShadow {
                anchors.fill: frame
                horizontalOffset: 0
                verticalOffset: 4
                radius: 12
                samples: 15
                cached: true
                color: "#33313244"
                source: frame
            }

            Rectangle {
                id: frame
                anchors.fill: parent
                anchors.margins: 24
                radius: 16
                color: plasmoid.configuration.cardBgColor || "#eef6fb"
                border.width: plasmoid.configuration.borderWidth > 0 ? plasmoid.configuration.borderWidth : 2
                border.color: plasmoid.configuration.accentColor || "#74c7ec"
                antialiasing: true

                ColumnLayout {
                    anchors.fill: parent
                    anchors.margins: 8
                    spacing: 6

                    Item {
                        Layout.fillWidth: true
                        Layout.fillHeight: true

                        Rectangle {
                            anchors.fill: parent
                            radius: 11
                            visible: root.useFit
                            color: {
                                var ac = Qt.color(plasmoid.configuration.accentColor || "#74c7ec")
                                return Qt.rgba(ac.r, ac.g, ac.b, 0.14)
                            }
                        }

                        Rectangle {
                            id: maskRect
                            anchors.fill: parent
                            radius: 11
                            visible: false
                        }

                        Image {
                            id: photo
                            anchors.fill: parent
                            anchors.margins: root.useFit ? 4 : 0
                            source: root.activeImage
                            sourceSize.width: 320
                            sourceSize.height: 320
                            fillMode: root.useFit ? Image.PreserveAspectFit : Image.PreserveAspectCrop
                            smooth: true
                            asynchronous: true
                            cache: !root.isMediaPlaying
                            layer.enabled: true
                            layer.effect: OpacityMask {
                                maskSource: maskRect
                            }
                        }

                        // Soft subtle pastel sheen border on photo
                        Rectangle {
                            anchors.fill: parent
                            radius: 11
                            color: "transparent"
                            border.width: 1
                            border.color: "#40ffffff"
                        }

                        // Toggle Fit/Crop mode on hover (great for transparent sprite cutouts!)
                        Rectangle {
                            anchors.top: parent.top
                            anchors.left: parent.left
                            anchors.margins: 6
                            width: 22
                            height: 22
                            radius: 11
                            visible: !root.isMediaPlaying && cardHover.hovered
                            color: root.useFit ? "#cc74c7ec" : "#aa1e1e2e"
                            border.width: 1
                            border.color: "#66ffffff"
                            z: 5

                            Text {
                                anchors.centerIn: parent
                                text: root.useFit ? "⤢" : "⊞"
                                color: root.useFit ? "#11111b" : "#cdd6f4"
                                font.pixelSize: 12
                                font.bold: true
                            }
                            MouseArea {
                                anchors.fill: parent
                                cursorShape: Qt.PointingHandCursor
                                onClicked: {
                                    if (root.fitMode === "auto") plasmoid.configuration.fitMode = root.useFit ? "crop" : "fit"
                                    else if (root.fitMode === "fit") plasmoid.configuration.fitMode = "crop"
                                    else plasmoid.configuration.fitMode = "auto"
                                }
                            }
                        }

                        // Toggle "Follow Now Playing" badge (visible on hover or when active)
                        Rectangle {
                            anchors.top: parent.top
                            anchors.right: parent.right
                            anchors.margins: 6
                            width: 22
                            height: 22
                            radius: 11
                            visible: cardHover.hovered || plasmoid.configuration.followMedia
                            color: plasmoid.configuration.followMedia ? "#cc74c7ec" : "#aa1e1e2e"
                            border.width: 1
                            border.color: "#66ffffff"
                            z: 5

                            Text {
                                anchors.centerIn: parent
                                text: "♪"
                                color: plasmoid.configuration.followMedia ? "#11111b" : "#cdd6f4"
                                font.pixelSize: 12
                                font.bold: true
                            }
                            MouseArea {
                                anchors.fill: parent
                                cursorShape: Qt.PointingHandCursor
                                onClicked: plasmoid.configuration.followMedia = !plasmoid.configuration.followMedia
                            }
                        }
                    }

                    Text {
                        Layout.fillWidth: true
                        Layout.bottomMargin: 2
                        text: root.activeCaption
                        horizontalAlignment: Text.AlignHCenter
                        elide: Text.ElideRight
                        color: plasmoid.configuration.captionColor || "#313244"
                        font.family: "Nunito"
                        font.pixelSize: 13
                        font.bold: true
                    }
                }

                HoverHandler {
                    id: cardHover
                }

                MouseArea {
                    anchors.fill: parent
                    z: -1
                    cursorShape: root.imageList.length > 1 ? Qt.PointingHandCursor : Qt.ArrowCursor
                    onClicked: {
                        if (!root.isMediaPlaying && root.imageList.length > 1) {
                            root.currentIndex = (root.currentIndex + 1) % root.imageList.length
                        }
                    }
                }
            }
        }
    }
}
