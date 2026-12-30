// Qt 6 C++ reference equivalent of examples/hello.pli
#include <QApplication>
#include <QLabel>
#include <QMainWindow>

int main(int argc, char *argv[])
{
    QApplication app(argc, argv);
    QMainWindow window;
    window.setWindowTitle("Hello Ut");
    window.resize(360, 160);

    auto *label = new QLabel("Hello, world!", &window);
    window.setCentralWidget(label);

    window.show();
    return app.exec();
}
