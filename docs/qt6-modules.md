# Qt 6 Modules (latest) — Reference Dump

Source: https://doc.qt.io/qt-6/qtmodules.html (Qt 6.12)

## Qt Essentials
- Qt Core — core non-graphical classes
- Qt D-Bus — IPC over D-Bus
- Qt GUI — base GUI classes
- Qt Network — network programming
- Qt Qml / Qml Core / Qml WorkerScript / Qml Models
- Qt Quick (+ Controls, Dialogs, Layouts, Test)
- Qt Test — unit testing
- Qt Widgets — C++ widgets

## Qt Add-Ons
Active Qt, Qt Bluetooth, Qt Canvas Painter, Qt CoAP, Qt Concurrent, Qt Graphs, Qt GRPC, Qt Help, Qt HTTP Server, Qt Image Formats, Qt Lottie Animation, Qt MQTT, Qt Multimedia, Qt Network Authorization, Qt NFC, Qt OPC UA, Qt OpenGL (+ Widgets), Qt Positioning, Qt Print Support, Qt Protobuf, Qt Qml Compiler, Qt Qml Design Support, Qt Qml Network, Qt Qml XmlListModel, Qt Quick 3D (+ Physics), Qt Quick Effects/Particles/Timeline, Qt Quick Widgets, Qt Remote Objects, Qt SCXML, Qt Sensors, Qt Serial Bus/Port, Qt Shader Tools, Qt Spatial Audio, Qt SQL, Qt State Machine, Qt SVG (+ Widgets), Qt TextToSpeech, Qt UI Tools, Qt Virtual Keyboard, Qt Wayland Compositor, Qt WebChannel, Qt WebSockets, Qt WebView, Qt XML, Qt 5 Compatibility APIs (Graphical Effects, Core).

## Qt 5 Core Compatibility APIs
Qt Core APIs that were in Qt 5 but not Qt 6.

## Deprecated Add-Ons
Qt 3D → Qt Quick 3D; Qt Charts → Qt Graphs; Qt Data Visualization → Qt Graphs.

## Extension Modules
Qt PDF, Qt WebEngine.

## Commercial
Qt Insight Tracker, Qt VNC Server.

## Implications for Ut
- Base widget set = Qt Widgets (QWidget hierarchy) + Qt GUI painting + Qt Core containers.
- Must NOT include Qt3-only APIs absent in Qt6: QCanvas, QWorkspace, QMultiLineEdit, QIconSet, QPtrList/QPtrVector/QDict family, old SIGNAL/SLOT string macros, QStyle v1, QSocket.
- Should include Qt6-restored/add-on equivalents where relevant: QGraphicsView/Scene (replaces QCanvas), QMdiArea (replaces QWorkspace), QTextEdit (replaces QMultiLineEdit), QIcon, QList/QVector/QMap/QHash containers, QNetworkAccessManager, QSqlDatabase, QDomDocument.
