#include "version.h"
#include <KAboutData>
#include <KIconTheme>
#include <KLocalizedQmlContext>
#include <KLocalizedString>
#include <QApplication>
#include <QCoroQml>
#include <QCoroQmlTask>
#include <QLocalServer>
#include <QLocalSocket>
#include <QLockFile>
#include <QQmlApplicationEngine>
#include <QQuickStyle>
#include <QStandardPaths>
#include <QUrl>
#include <QtQml>

#include <QQuickWindow>
#include <QStringLiteral>

int main(int argc, char * argv[])
{
	KIconTheme::initTheme();
	QApplication app(argc, argv);
	KLocalizedString::setApplicationDomain("wivrn-dashboard");
	app.setOrganizationName(QStringLiteral("wivrn"));

	// Only one dashboard (and tray icon): starting it again shows the running one.
	const QString runtime_dir = QStandardPaths::writableLocation(QStandardPaths::RuntimeLocation);
	const QString endpoint = runtime_dir + "/wivrn-dashboard";
	QLockFile lock(endpoint + ".lock");
	lock.setStaleLockTime(0); // held for the whole run, only a dead owner makes it stale
	if (not lock.tryLock() and lock.error() == QLockFile::LockFailedError)
	{
		QLocalSocket running;
		running.connectToServer(endpoint);
		return running.waitForConnected(1000) ? 0 : 1;
	}
	QLocalServer activation;
	QLocalServer::removeServer(endpoint);
	activation.listen(endpoint);

	KAboutData aboutData(
	        QStringLiteral("wivrn-dashboard"),
	        i18nc("@title", "WiVRn"),
	        wivrn::display_version(),
	        i18n("WiVRn server"),
	        KAboutLicense::GPL_V3,
	        i18n("(c) 2022-2026 WiVRn development team"));

	aboutData.setDesktopFileName(QStringLiteral("io.github.wivrn.wivrn"));
	aboutData.setOrganizationDomain("wivrn.github.io");

	aboutData.setHomepage("https://github.com/WiVRn/WiVRn");
	aboutData.setBugAddress("https://github.com/WiVRn/WiVRn/issues");
	aboutData.setProgramLogo(QIcon(":/qml/wivrn.svg"));

	aboutData.addComponent(
	        i18n("Monado"),
	        i18n("OpenXR runtime"),
	        "",
	        "https://monado.dev/",
	        KAboutLicense::BSL_V1);

	// Set aboutData as information about the app
	KAboutData::setApplicationData(aboutData);

	QCoro::Qml::registerTypes();

	// Work around QTBUG-45105, QTBUG-46074, QTBUG-51112: flicker when resizing
	QQuickWindow::setSceneGraphBackend(QString::fromLatin1("software"));

	QApplication::setStyle(QStringLiteral("breeze"));
	if (qEnvironmentVariableIsEmpty("QT_QUICK_CONTROLS_STYLE"))
	{
		QQuickStyle::setStyle(QStringLiteral("org.kde.desktop"));
	}

	QQmlApplicationEngine engine;

	KLocalization::setupLocalizedContext(&engine);
	engine.loadFromModule("io.github.wivrn.wivrn", "Main");

	if (engine.rootObjects().isEmpty())
	{
		return -1;
	}

	QObject::connect(&activation, &QLocalServer::newConnection, &app, [&]() {
		while (activation.hasPendingConnections())
			activation.nextPendingConnection()->deleteLater();
		if (auto window = qobject_cast<QQuickWindow *>(engine.rootObjects().first()))
		{
			window->show();
			window->raise();
			window->requestActivate();
		}
	});

	// Device Status requests this only after the server has stopped.
	const QString quit_endpoint = runtime_dir + "/wivrn-dashboard-quit";
	QLocalServer quit_listener;
	quit_listener.setSocketOptions(QLocalServer::UserAccessOption);
	QLocalServer::removeServer(quit_endpoint);
	QObject::connect(&quit_listener, &QLocalServer::newConnection, &app, [&]() {
		while (quit_listener.hasPendingConnections())
		{
			auto socket = quit_listener.nextPendingConnection();
			if ((socket->bytesAvailable() or socket->waitForReadyRead(200)) and socket->readAll() == "quit")
				app.exit(0);
			socket->deleteLater();
		}
	});
	quit_listener.listen(quit_endpoint);

	return app.exec();
}
