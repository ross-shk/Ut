#include <QByteArray>
#include <QCoreApplication>
#include <QCryptographicHash>
#include <QFile>
#include <QImage>
#include <QJsonArray>
#include <QJsonDocument>
#include <QJsonObject>
#include <QRect>
#include <QSaveFile>
#include <QSysInfo>
#include <QtGlobal>

#include <stdexcept>

static void require(bool condition, const char *message)
{
    if (!condition)
        throw std::runtime_error(message);
}

static int integer(const QJsonValue &value)
{
    require(value.isDouble(), "integer argument is missing or not a number");
    const int result = value.toInt();
    require(value.toDouble() == static_cast<double>(result), "argument is not int32");
    return result;
}

static int integer(const QJsonObject &object, const char *key)
{
    return integer(object.value(QLatin1String(key)));
}

static QByteArray bytes(const QJsonObject &object, const char *key)
{
    const QJsonValue encoded = object.value(QLatin1String(key));
    require(encoded.isString(), "byte argument is missing or not a string");
    const QString hex = encoded.toString();
    require(hex.size() % 2 == 0, "hex byte argument has odd length");
    const QByteArray result = QByteArray::fromHex(hex.toLatin1());
    require(result.toHex() == hex.toLower().toLatin1(), "invalid hex byte argument");
    return result;
}

static QRect rectangle(const QJsonObject &object)
{
    return QRect(integer(object, "x"), integer(object, "y"),
                 integer(object, "w"), integer(object, "h"));
}

static QJsonObject intResult(int value)
{
    return QJsonObject{{QStringLiteral("kind"), QStringLiteral("int32")},
                       {QStringLiteral("value"), value}};
}

static QJsonObject bytesResult(const QByteArray &value)
{
    return QJsonObject{{QStringLiteral("kind"), QStringLiteral("bytes")},
                       {QStringLiteral("hex"), QString::fromLatin1(value.toHex())}};
}

static QJsonObject rectResult(int rc, const QRect &value)
{
    return QJsonObject{
        {QStringLiteral("kind"), QStringLiteral("rect")},
        {QStringLiteral("rc"), rc},
        {QStringLiteral("value"), QJsonArray{value.x(), value.y(), value.width(), value.height()}}
    };
}

static QImage imageArgument(const QJsonObject &object)
{
    const int width = integer(object, "width");
    const int height = integer(object, "height");
    const QJsonArray pixels = object.value(QStringLiteral("pixels")).toArray();
    const qint64 expected = static_cast<qint64>(width) * static_cast<qint64>(height);
    require(width > 0 && height > 0 && expected <= 16 * 1024 * 1024 &&
            pixels.size() == expected, "invalid image dimensions or pixel count");
    QImage image(width, height, QImage::Format_RGB32);
    require(!image.isNull(), "QImage allocation failed");
    for (int y = 0; y < height; ++y) {
        for (int x = 0; x < width; ++x) {
            const int rgb = integer(pixels.at(y * width + x));
            require(rgb >= 0 && rgb <= 0x00ffffff, "RGB pixel is outside 24-bit range");
            image.setPixel(x, y, qRgb(qRed(rgb), qGreen(rgb), qBlue(rgb)));
        }
    }
    return image;
}

static QJsonObject imageResult(const QImage &image)
{
    require(!image.isNull(), "Qt returned a null image for a valid differential case");
    QJsonArray pixels;
    for (int y = 0; y < image.height(); ++y) {
        for (int x = 0; x < image.width(); ++x) {
            const QRgb value = image.pixel(x, y);
            pixels.append((qRed(value) << 16) | (qGreen(value) << 8) | qBlue(value));
        }
    }
    return QJsonObject{
        {QStringLiteral("kind"), QStringLiteral("image")},
        {QStringLiteral("width"), image.width()},
        {QStringLiteral("height"), image.height()},
        {QStringLiteral("pixels"), pixels}
    };
}

static QJsonObject runCase(const QJsonObject &test)
{
    const QString op = test.value(QStringLiteral("op")).toString();
    const QJsonObject args = test.value(QStringLiteral("args")).toObject();
    if (op == QStringLiteral("ustring.index_of")) {
        const QByteArray haystack = bytes(args, "haystack");
        const QByteArray needle = bytes(args, "needle");
        const int from = integer(args, "from");
        require(from >= 0 && from <= haystack.size(), "index_of from is outside Ut's valid domain");
        return intResult(static_cast<int>(haystack.indexOf(needle, from)));
    }
    if (op == QStringLiteral("ustring.mid")) {
        const QByteArray source = bytes(args, "source");
        const int pos = integer(args, "pos");
        const int count = integer(args, "count");
        require(pos >= 0 && pos <= source.size() && count >= 0,
                "mid arguments are outside Ut's valid domain");
        return bytesResult(source.mid(pos, count));
    }
    if (op == QStringLiteral("urect.contains")) {
        const QRect rect = rectangle(args.value(QStringLiteral("rect")).toObject());
        const QPoint point(integer(args, "px"), integer(args, "py"));
        return intResult(rect.contains(point) ? 1 : 0);
    }
    if (op == QStringLiteral("urect.intersected")) {
        const QRect left = rectangle(args.value(QStringLiteral("left")).toObject());
        const QRect right = rectangle(args.value(QStringLiteral("right")).toObject());
        return rectResult(0, left.intersected(right));
    }
    if (op == QStringLiteral("uimage.copy")) {
        const QImage source = imageArgument(args.value(QStringLiteral("source")).toObject());
        const QRect area(integer(args, "x"), integer(args, "y"),
                         integer(args, "w"), integer(args, "h"));
        require(area.width() > 0 && area.height() > 0, "copy dimensions must be positive");
        return imageResult(source.copy(area));
    }
    if (op == QStringLiteral("uimage.mirrored")) {
        const QImage source = imageArgument(args.value(QStringLiteral("source")).toObject());
        const int horizontal = integer(args, "horizontal");
        const int vertical = integer(args, "vertical");
        require((horizontal == 0 || horizontal == 1) &&
                (vertical == 0 || vertical == 1), "mirror flags must be boolean");
        return imageResult(source.mirrored(horizontal != 0, vertical != 0));
    }
    throw std::runtime_error("unsupported operation");
}

int main(int argc, char **argv)
{
    QCoreApplication application(argc, argv);
    if (argc != 3) {
        qFatal("usage: qt_diff_qt <cases.json> <golden.json>");
    }
    try {
        QFile input(QString::fromLocal8Bit(argv[1]));
        require(input.open(QIODevice::ReadOnly), "cannot open case file");
        const QByteArray inputBytes = input.readAll();
        const QJsonDocument document = QJsonDocument::fromJson(inputBytes);
        require(document.isObject(), "case file is not a JSON object");
        const QJsonObject root = document.object();
        require(root.value(QStringLiteral("schema")).toInt() == 1, "unsupported case schema");
        QJsonArray results;
        const QJsonArray cases = root.value(QStringLiteral("cases")).toArray();
        for (const QJsonValue &value : cases) {
            const QJsonObject test = value.toObject();
            results.append(QJsonObject{
                {QStringLiteral("id"), test.value(QStringLiteral("id"))},
                {QStringLiteral("op"), test.value(QStringLiteral("op"))},
                {QStringLiteral("result"), runCase(test)}
            });
        }
        const QJsonObject producer{
            {QStringLiteral("name"), QStringLiteral("qt")},
            {QStringLiteral("version"), QString::fromLatin1(qVersion())},
            {QStringLiteral("os"), QSysInfo::prettyProductName()},
            {QStringLiteral("architecture"), QSysInfo::currentCpuArchitecture()}
        };
        const QJsonObject output{
            {QStringLiteral("schema"), 1},
            {QStringLiteral("domain"), root.value(QStringLiteral("domain"))},
            {QStringLiteral("case_file_sha256"), QString::fromLatin1(
                QCryptographicHash::hash(inputBytes, QCryptographicHash::Sha256).toHex())},
            {QStringLiteral("producer"), producer},
            {QStringLiteral("results"), results}
        };
        QSaveFile destination(QString::fromLocal8Bit(argv[2]));
        require(destination.open(QIODevice::WriteOnly), "cannot open golden output");
        const QByteArray encoded = QJsonDocument(output).toJson(QJsonDocument::Indented);
        require(destination.write(encoded) == encoded.size(), "cannot write complete golden output");
        require(destination.commit(), "cannot commit golden output");
        return 0;
    } catch (const std::exception &error) {
        qCritical("qt_diff_qt: %s", error.what());
        return 2;
    }
}
