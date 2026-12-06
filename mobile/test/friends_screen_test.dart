import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';

import 'package:gamehub_mobile/core/models/friend.dart';
import 'package:gamehub_mobile/core/network/api_client.dart';
import 'package:gamehub_mobile/core/theme/app_theme.dart';
import 'package:gamehub_mobile/features/friends/data/friends_repository.dart';
import 'package:gamehub_mobile/features/friends/presentation/friends_screen.dart';
import 'package:gamehub_mobile/features/friends/state/friends_controller.dart';
import 'package:gamehub_mobile/features/friends/state/friends_scope.dart';

void main() {
  testWidgets('amigos mostra pedidos recebidos e permite aceitar', (
    WidgetTester tester,
  ) async {
    final _FakeFriendsController controller = _FakeFriendsController(
      friends: <Friend>[_friend(3, 'Carla Souza')],
      incoming: <FriendRequest>[
        _request(1, 'Bruno Lima', FriendRequestDirection.incoming),
      ],
    );

    await tester.pumpWidget(_wrap(controller));
    await tester.pumpAndSettle();

    expect(find.text('Amigos'), findsOneWidget);
    expect(find.text('PEDIDOS RECEBIDOS'), findsOneWidget);
    expect(find.text('Bruno Lima'), findsOneWidget);
    expect(find.text('Aceitar'), findsOneWidget);
    expect(find.text('Recusar'), findsOneWidget);

    await tester.tap(find.text('Aceitar'));
    await tester.pumpAndSettle();
    expect(controller.accepted?.id, 1);

    // A lista de amigos fica abaixo; rola ate ela para conferir.
    await tester.scrollUntilVisible(
      find.text('Carla Souza'),
      220,
      scrollable: find.byType(Scrollable).first,
    );
    expect(find.text('Carla Souza'), findsOneWidget);
    expect(tester.takeException(), isNull);

    controller.dispose();
  });

  testWidgets('enviar pedido por username chama o controller', (
    WidgetTester tester,
  ) async {
    final _FakeFriendsController controller = _FakeFriendsController();

    await tester.pumpWidget(_wrap(controller));
    await tester.pumpAndSettle();

    await tester.enterText(find.byType(TextField), 'amigo.teste');
    await tester.tap(find.text('Enviar pedido'));
    await tester.pumpAndSettle();

    expect(controller.sentUsername, 'amigo.teste');

    controller.dispose();
  });

  testWidgets('username vazio não envia e mostra o erro', (
    WidgetTester tester,
  ) async {
    final _FakeFriendsController controller = _FakeFriendsController();

    await tester.pumpWidget(_wrap(controller));
    await tester.pumpAndSettle();

    await tester.tap(find.text('Enviar pedido'));
    await tester.pumpAndSettle();

    expect(controller.sentUsername, isNull);
    expect(find.text('Informe o username do seu amigo.'), findsOneWidget);

    controller.dispose();
  });
}

Widget _wrap(FriendsController controller) {
  return MaterialApp(
    theme: AppTheme.dark(),
    home: FriendsScope(controller: controller, child: const FriendsScreen()),
  );
}

Friend _friend(int id, String name) {
  return Friend(
    id: id,
    name: name,
    email: '${name.split(' ').first.toLowerCase()}@exemplo.com',
  );
}

FriendRequest _request(
  int id,
  String otherName,
  FriendRequestDirection direction,
) {
  return FriendRequest(
    id: id,
    status: FriendshipStatus.pending,
    statusLabel: 'Pendente',
    direction: direction,
    createdAt: DateTime(2026, 1, 1),
    user: _friend(id + 100, otherName),
  );
}

class _FakeFriendsController extends FriendsController {
  _FakeFriendsController({
    this.friends = const <Friend>[],
    this.incoming = const <FriendRequest>[],
  }) : super(FriendsRepository(ApiClient(baseUrl: 'http://127.0.0.1')));

  @override
  final List<Friend> friends;
  @override
  final List<FriendRequest> incoming;
  @override
  List<FriendRequest> get outgoing => const <FriendRequest>[];

  String? sentUsername;
  FriendRequest? accepted;
  FriendRequest? rejected;

  @override
  FriendsStatus get status => FriendsStatus.loaded;

  @override
  String? get errorMessage => null;

  @override
  Future<void> refresh() async {}

  @override
  Future<void> sendRequest(String username) async {
    sentUsername = username;
  }

  @override
  Future<void> accept(FriendRequest request) async {
    accepted = request;
  }

  @override
  Future<void> reject(FriendRequest request) async {
    rejected = request;
  }
}
