import 'dart:convert';

import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:shared_preferences/shared_preferences.dart';

import 'package:gamehub_mobile/core/network/api_client.dart';
import 'package:gamehub_mobile/core/storage/token_storage.dart';
import 'package:gamehub_mobile/features/auth/data/auth_repository.dart';
import 'package:gamehub_mobile/features/auth/state/auth_controller.dart';

void main() {
  test('exclusão chama API e limpa token e estado autenticado', () async {
    SharedPreferences.setMockInitialValues(<String, Object>{
      'gamehub.access_token': 'token-de-teste',
    });
    final List<http.Request> requests = <http.Request>[];
    final MockClient httpClient = MockClient((http.Request request) async {
      requests.add(request);
      if (request.method == 'GET') {
        return http.Response(
          jsonEncode(<String, Object>{
            'id': 7,
            'name': 'Ana',
            'email': 'ana@example.com',
            'created_at': '2026-11-26T00:00:00Z',
          }),
          200,
        );
      }
      if (request.method == 'DELETE') {
        return http.Response('', 204);
      }
      return http.Response('Not found', 404);
    });

    final ApiClient api = ApiClient(
      httpClient: httpClient,
      baseUrl: 'http://localhost',
    );
    final TokenStorage storage = TokenStorage();
    final AuthController auth = AuthController(
      repository: AuthRepository(api),
      storage: storage,
    );

    await auth.bootstrap();
    expect(auth.status, AuthStatus.authenticated);
    expect(await auth.deleteAccount(), isNull);

    expect(requests.last.method, 'DELETE');
    expect(requests.last.url.path, '/api/v1/auth/me');
    expect(requests.last.headers['authorization'], 'Bearer token-de-teste');
    expect(await storage.readToken(), isNull);
    expect(auth.status, AuthStatus.unauthenticated);
    expect(auth.user, isNull);

    auth.dispose();
    api.dispose();
  });
}
