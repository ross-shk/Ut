// Qt 6 C++ reference equivalent of examples/tabs.pli
#include <QApplication>
#include <QLabel>
#include <QMainWindow>
#include <QPushButton>
#include <QTabWidget>
#include <QTimer>
#include <QWidget>

int main(int argc, char *argv[])
{
    QApplication app(argc, argv);
    const bool after = app.arguments().contains("--after");

    QMainWindow window;
    window.setWindowTitle("Tab Demo");
    window.resize(480, 320);

    auto *tabs = new QTabWidget(&window);
    const QString titles[3] = {"Page 1", "Page 2", "Page 3"};
    const QString texts[3] = {"Content of page one",
                              "Content of page two",
                              "Content of page three"};
    for (int i = 0; i < 3; ++i) {
        auto *page = new QWidget(tabs);
        auto *label = new QLabel(texts[i], page);
        label->setGeometry(20, 20, 300, 24);
        auto *button = new QPushButton(
            QString("Button on page %1").arg(i + 1), page);
        button->setGeometry(20, 56, 140, 28);
        tabs->addTab(page, titles[i]);
    }
    tabs->setCurrentIndex(0);
    window.setCentralWidget(tabs);

    window.show();

    if (after) {
        QTimer::singleShot(300, [tabs]() {
            tabs->setCurrentIndex(1);
        });
    }
    return app.exec();
}
