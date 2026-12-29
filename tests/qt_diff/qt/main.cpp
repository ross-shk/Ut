#include <QByteArray>
#include <QCoreApplication>
#include <QCryptographicHash>
#include <QFile>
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
