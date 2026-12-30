// Qt 6 C++ reference equivalent of examples/calculator.pli
#include <QApplication>
#include <QGridLayout>
#include <QHash>
#include <QLabel>
#include <QMainWindow>
#include <QPushButton>
#include <QStatusBar>
#include <QTimer>
#include <QWidget>

int main(int argc, char *argv[])
{
    QApplication app(argc, argv);
    const bool after = app.arguments().contains("--after");

    QMainWindow window;
    window.setWindowTitle("Calculator");
    window.resize(404, 230);
    window.statusBar();

    auto *central = new QWidget(&window);
    auto *layout = new QGridLayout(central);
    layout->setContentsMargins(14, 14, 14, 14);
    layout->setSpacing(10);

    auto *display = new QLabel("0", central);
    layout->addWidget(display, 0, 0, 1, 4);

    long long accumulator = 0;
    long long currentValue = 0;
    int operation = 0; // 1='+', 2='-', 3='*', 4='/'
    bool hasOperation = false;

    auto refresh = [display, &currentValue]() {
        display->setText(QString::number(currentValue));
    };
    auto digit = [&, refresh](int d) {
        currentValue = currentValue * 10 + d;
        refresh();
    };
    auto setOp = [&, refresh](int op) {
        accumulator = currentValue;
        currentValue = 0;
        operation = op;
        hasOperation = true;
        refresh();
    };
    auto equals = [&, refresh]() {
        if (hasOperation) {
            switch (operation) {
            case 1: currentValue = accumulator + currentValue; break;
            case 2: currentValue = accumulator - currentValue; break;
            case 3: currentValue = accumulator * currentValue; break;
            case 4: currentValue = currentValue != 0
                        ? accumulator / currentValue : 0; break;
            }
            hasOperation = false;
            accumulator = 0;
            operation = 0;
        }
        refresh();
    };
    auto clear = [&, refresh]() {
        accumulator = 0;
        currentValue = 0;
        operation = 0;
        hasOperation = false;
        refresh();
    };

    const QString keys = "789/456*123-C0=+";
    QHash<QString, QPushButton *> buttons;
    for (int k = 0; k < 16; ++k) {
        const QString key = keys.mid(k, 1);
        const int row = k / 4 + 1;
        const int col = k % 4;
        auto *button = new QPushButton(key, central);
        button->setMinimumSize(84, 28);
        layout->addWidget(button, row, col);
        buttons.insert(key, button);

        if (key.at(0).isDigit()) {
            const int d = key.toInt();
            QObject::connect(button, &QPushButton::clicked,
                             central, [digit, d]() { digit(d); });
        } else if (key == "C") {
            QObject::connect(button, &QPushButton::clicked,
                             central, clear);
        } else if (key == "=") {
            QObject::connect(button, &QPushButton::clicked,
                             central, equals);
        } else {
            const int op = (key == "+") ? 1 : (key == "-") ? 2
                         : (key == "*") ? 3 : 4;
            QObject::connect(button, &QPushButton::clicked,
                             central, [setOp, op]() { setOp(op); });
        }
    }

    window.setCentralWidget(central);
    window.show();

    if (after) {
        QTimer::singleShot(300, [&]() {
            buttons["7"]->click();
            buttons["+"]->click();
            buttons["5"]->click();
            buttons["="]->click();
        });
    }
    return app.exec();
}
