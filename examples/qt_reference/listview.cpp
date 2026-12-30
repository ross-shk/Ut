// Qt 6 C++ reference equivalent of examples/listview.pli
#include <QApplication>
#include <QListView>
#include <QMainWindow>
#include <QStringListModel>
#include <QTimer>

int main(int argc, char *argv[])
{
    QApplication app(argc, argv);
    const bool after = app.arguments().contains("--after");

    QMainWindow window;
    window.setWindowTitle("List View Demo");
    window.resize(360, 380);

    auto *model = new QStringListModel(&window);
    model->setStringList({"Alpha", "Beta", "Gamma", "Delta",
                          "Epsilon", "Zeta", "Eta"});

    auto *listView = new QListView(&window);
    listView->setModel(model);
    listView->setCurrentIndex(model->index(2, 0));
    window.setCentralWidget(listView);

    window.show();

    if (after) {
        QTimer::singleShot(300, [listView, model]() {
            listView->setCurrentIndex(model->index(4, 0));
        });
    }
    return app.exec();
}
