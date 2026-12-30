// Qt 6 C++ reference equivalent of examples/ut_demo.pli
#include <QApplication>
#include <QCheckBox>
#include <QComboBox>
#include <QGridLayout>
#include <QLabel>
#include <QLineEdit>
#include <QMainWindow>
#include <QPushButton>
#include <QSlider>
#include <QStatusBar>
#include <QTimer>
#include <QWidget>

int main(int argc, char *argv[])
{
    QApplication app(argc, argv);
    const bool after = app.arguments().contains("--after");

    QMainWindow window;
    window.setWindowTitle("Ut GUI Demo");
    window.resize(520, 390);
    window.statusBar()->showMessage("Ready");

    auto *central = new QWidget(&window);
    auto *layout = new QGridLayout(central);
    layout->setContentsMargins(18, 14, 18, 14);
    layout->setSpacing(8);

    auto *header = new QLabel("Welcome to the Ut GUI demo", central);
    layout->addWidget(header, 0, 0, 1, 2);

    auto *nameLabel = new QLabel("Your name:", central);
    layout->addWidget(nameLabel, 1, 0, 1, 1);

    auto *nameEdit = new QLineEdit("Ada Lovelace", central);
    layout->addWidget(nameEdit, 1, 1, 1, 1);

    auto *greetButton = new QPushButton("Say hello", central);
    layout->addWidget(greetButton, 2, 1, 1, 1, Qt::AlignLeft);

    auto *excitedBox = new QCheckBox("Excited", central);
    excitedBox->setChecked(true);
    layout->addWidget(excitedBox, 3, 1, 1, 1, Qt::AlignLeft);

    auto *shoutBox = new QCheckBox("Shout (uppercase)", central);
    shoutBox->setChecked(false);
    layout->addWidget(shoutBox, 4, 1, 1, 1, Qt::AlignLeft);

    auto *styleLabel = new QLabel("Greeting style:", central);
    layout->addWidget(styleLabel, 5, 0, 1, 1);

    auto *styleCombo = new QComboBox(central);
    styleCombo->addItem("Hello");
    styleCombo->addItem("Hi");
    styleCombo->addItem("Howdy");
    styleCombo->setCurrentIndex(0);
    layout->addWidget(styleCombo, 5, 1, 1, 1);

    auto *levelLabel = new QLabel("Excitement level:", central);
    layout->addWidget(levelLabel, 6, 0, 1, 1);

    auto *levelSlider = new QSlider(Qt::Horizontal, central);
    levelSlider->setRange(0, 5);
    levelSlider->setValue(2);
    layout->addWidget(levelSlider, 6, 1, 1, 1);

    auto *clearButton = new QPushButton("Reset demo", central);
    layout->addWidget(clearButton, 7, 1, 1, 1, Qt::AlignLeft);

    auto *outputLabel = new QLabel("Hello, Ada Lovelace!!!", central);
    layout->addWidget(outputLabel, 8, 0, 1, 2);

    layout->setColumnStretch(0, 0);
    layout->setColumnStretch(1, 1);

    auto refresh = [&]() {
        QString name = nameEdit->text();
        if (shoutBox->isChecked()) {
            name = name.toUpper();
        }
        while (!name.isEmpty() && name.endsWith(' ')) {
            name.chop(1);
        }
        if (name.isEmpty()) {
            name = "world";
        }

        QString msg;
        const int style = styleCombo->currentIndex();
        if (style == 1) {
            msg = "Hi, " + name;
        } else if (style == 2) {
            msg = "Howdy, " + name;
        } else {
            msg = "Hello, " + name;
        }

        if (excitedBox->isChecked()) {
            msg += "!";
            for (int i = 0; i < levelSlider->value(); ++i) {
                msg += "!";
            }
        } else {
            msg += ".";
        }
        outputLabel->setText(msg);
        window.statusBar()->showMessage("Greeting updated");
    };

    QObject::connect(greetButton, &QPushButton::clicked,
                     &window, refresh);
    QObject::connect(nameEdit, &QLineEdit::returnPressed,
                     &window, refresh);
    QObject::connect(excitedBox, &QCheckBox::toggled,
                     &window, refresh);
    QObject::connect(shoutBox, &QCheckBox::toggled,
                     &window, refresh);
    QObject::connect(levelSlider, &QSlider::valueChanged,
                     &window, refresh);
    QObject::connect(styleCombo,
                     QOverload<int>::of(&QComboBox::currentIndexChanged),
                     &window, refresh);
    QObject::connect(clearButton, &QPushButton::clicked, &window, [&]() {
        nameEdit->setText("Ada Lovelace");
        excitedBox->setChecked(true);
        shoutBox->setChecked(false);
        levelSlider->setValue(2);
        styleCombo->setCurrentIndex(0);
        refresh();
    });

    window.setCentralWidget(central);
    window.show();

    if (after) {
        QTimer::singleShot(300, [&]() {
            nameEdit->setText("Grace Hopper");
            greetButton->click();
        });
    }
    return app.exec();
}
