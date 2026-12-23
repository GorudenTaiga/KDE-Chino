import QtQuick
import org.kde.kwindowsystem
import org.kde.taskmanager as TaskManager

// `covered` bernilai true jika jendela maximize atau layar penuh menutupi desktop di layar ini.
Item {
    id: root

    property rect screenGeometry
    // "Tampilkan desktop" menyembunyikan jendela tanpa meminimalkannya.
    readonly property bool covered: hasCover && !KWindowSystem.showingDesktop
    property bool hasCover: false

    TaskManager.ActivityInfo { id: activityInfo }

    TaskManager.VirtualDesktopInfo { id: desktopInfo }

    TaskManager.TasksModel {
        id: tasks
        groupMode: TaskManager.TasksModel.GroupDisabled
        activity: activityInfo.currentActivity
        filterByActivity: true
        virtualDesktop: desktopInfo.currentDesktop
        filterByVirtualDesktop: true
        screenGeometry: root.screenGeometry
        filterByScreen: true
        filterMinimized: true
        // Bukan restart(): judul yang terus berubah akan menunda pemeriksaan selamanya.
        onDataChanged: check.start()
        onCountChanged: check.start()
    }

    // Satu perubahan jendela mengirim banyak sinyal sekaligus.
    Timer {
        id: check
        interval: 100
        running: true
        onTriggered: {
            var found = false
            for (var i = 0; i < tasks.count && !found; i++) {
                var task = tasks.index(i, 0)
                found = !!(tasks.data(task, TaskManager.AbstractTasksModel.IsMaximized)
                        || tasks.data(task, TaskManager.AbstractTasksModel.IsFullScreen))
            }
            root.hasCover = found
        }
    }
}
