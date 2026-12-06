import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';

import 'package:gamehub_mobile/core/models/app_notification.dart';
import 'package:gamehub_mobile/core/network/api_client.dart';
import 'package:gamehub_mobile/core/theme/app_theme.dart';
import 'package:gamehub_mobile/features/notifications/data/notifications_repository.dart';
import 'package:gamehub_mobile/features/notifications/presentation/notification_bell.dart';
import 'package:gamehub_mobile/features/notifications/state/notifications_controller.dart';
import 'package:gamehub_mobile/features/notifications/state/notifications_scope.dart';

void main() {
  testWidgets('sino mostra o badge e a lista de notificações', (
    WidgetTester tester,
  ) async {
    final _FakeNotificationsController controller = _FakeNotificationsController(
      NotificationFeed(
        unread: 2,
        items: <AppNotification>[
          AppNotification(
            id: 1,
            type: NotificationType.friendRequest,
            typeLabel: 'Pedido de amizade',
            title: 'Novo pedido de amizade',
            body: 'Bruno quer ser seu amigo.',
            read: false,
            createdAt: DateTime(2026, 1, 1),
          ),
          AppNotification(
            id: 2,
            type: NotificationType.wishlistReleased,
            typeLabel: 'Jogo lançado',
            title: 'Jogo da sua lista saiu',
            body: 'Hades II já está disponível.',
            read: false,
            createdAt: DateTime(2026, 1, 1),
          ),
        ],
      ),
    );

    await tester.pumpWidget(
      MaterialApp(
        theme: AppTheme.dark(),
        home: NotificationsScope(
          controller: controller,
          child: const Scaffold(body: Center(child: NotificationBell())),
        ),
      ),
    );
    await tester.pumpAndSettle();

    expect(find.text('2'), findsOneWidget);

    await tester.tap(find.byTooltip('Notificações'));
    await tester.pumpAndSettle();

    expect(find.text('Notificações'), findsOneWidget);
    expect(find.text('Novo pedido de amizade'), findsOneWidget);
    expect(find.text('Jogo da sua lista saiu'), findsOneWidget);
    expect(find.text('Marcar todas como lidas'), findsOneWidget);

    await tester.tap(find.text('Marcar todas como lidas'));
    await tester.pumpAndSettle();
    expect(controller.markedAll, isTrue);

    controller.dispose();
  });

  testWidgets('sem notificações não há badge', (WidgetTester tester) async {
    final _FakeNotificationsController controller = _FakeNotificationsController(
      NotificationFeed.empty,
    );

    await tester.pumpWidget(
      MaterialApp(
        theme: AppTheme.dark(),
        home: NotificationsScope(
          controller: controller,
          child: const Scaffold(body: Center(child: NotificationBell())),
        ),
      ),
    );
    await tester.pumpAndSettle();

    expect(find.text('0'), findsNothing);

    controller.dispose();
  });
}

class _FakeNotificationsController extends NotificationsController {
  _FakeNotificationsController(this._feed)
      : super(NotificationsRepository(ApiClient(baseUrl: 'http://127.0.0.1')));

  final NotificationFeed _feed;

  bool markedAll = false;

  @override
  NotificationFeed get feed => _feed;

  @override
  List<AppNotification> get items => _feed.items;

  @override
  int get unread => _feed.unread;

  @override
  bool get loading => false;

  @override
  String? get errorMessage => null;

  @override
  Future<void> markAllRead() async {
    markedAll = true;
  }
}
