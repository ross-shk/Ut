// Qt 6 C++ reference equivalent of examples/simple_gui.pli
#include <QApplication>
#include <QGridLayout>
#include <QLabel>
#include <QMainWindow>
#include <QPushButton>
#include <QTimer>
#include <QWidget>

int main(int argc, char *argv[])
{
    QApplication app(argc, argv);
    const bool after = app.arguments().contains("--after");

    QMainWindow window;
    window.setWindowTitle("Simple Ut GUI");
    window.resize(400, 300);

    auto *central = new QWidget(&window);
    auto *layout = new QGridLayout(central);
    layout->setContentsMargins(24, 24, 24, 24);
    layout->setSpacing(12);

    auto *label = new QLabel("Click the button below", central);
    layout->addWidget(label, 0, 0);

    auto *button = new QPushButton("Click Me", central);
    layout->addWidget(button, 1, 0, Qt::AlignLeft);

    QObject::connect(button, &QPushButton::clicked, label, [label]() {
        label->setText("Button clicked!");
    });

    window.setCentralWidget(central);
    window.show();

    if (after) {
        QTimer::singleShot(300, button, &QPushButton::click);
    }
    return app.exec();
}
