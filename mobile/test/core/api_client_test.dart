import 'package:flutter_test/flutter_test.dart';
import 'package:recup/core/api/api_client.dart';
import 'package:recup/core/auth/token_storage.dart';

import 'fake_adapter.dart';

void main() {
  late InMemoryTokenStorage storage;
  late int sessionExpiredCalls;

  setUp(() {
    storage = InMemoryTokenStorage(const Tokens(accessToken: 'vieux', refreshToken: 'refresh-1'));
    sessionExpiredCalls = 0;
  });

  ApiClient buildClient(FakeAdapter adapter) => ApiClient(
    baseUrl: 'http://api.test',
    tokenStorage: storage,
    onSessionExpired: () => sessionExpiredCalls++,
    adapter: adapter,
  );

  test('ajoute le jeton d\'accès aux requêtes', () async {
    final adapter = FakeAdapter((_) async => (200, {'ok': true}));
    await buildClient(adapter).dio.get<void>('/v1/me');
    expect(adapter.requests.single.headers['Authorization'], 'Bearer vieux');
  });

  test('n\'ajoute pas de jeton aux routes publiques', () async {
    final adapter = FakeAdapter((_) async => (202, {}));
    await buildClient(adapter).dio.post<void>('/v1/auth/code', options: ApiClient.public);
    expect(adapter.requests.single.headers.containsKey('Authorization'), isFalse);
  });

  test('sur un 401, renouvelle les jetons puis rejoue la requête', () async {
    final adapter = FakeAdapter((request) async {
      if (request.path == '/v1/auth/refresh') {
        return (200, {'access_token': 'neuf', 'refresh_token': 'refresh-2', 'expires_in_seconds': 900});
      }
      final auth = request.headers['Authorization'];
      return auth == 'Bearer neuf'
          ? (200, {'id': 'u1'})
          : (
              401,
              {
                'error': {'code': 'invalid_token'},
              },
            );
    });

    final response = await buildClient(adapter).dio.get<Map<String, dynamic>>('/v1/me');

    expect(response.data, {'id': 'u1'});
    expect((await storage.read())!.refreshToken, 'refresh-2');
    expect(adapter.requests.map((r) => r.path), ['/v1/me', '/v1/auth/refresh', '/v1/me']);
  });

  test('plusieurs 401 simultanés ne déclenchent qu\'un seul renouvellement', () async {
    final adapter = FakeAdapter((request) async {
      if (request.path == '/v1/auth/refresh') {
        await Future<void>.delayed(const Duration(milliseconds: 20));
        return (200, {'access_token': 'neuf', 'refresh_token': 'refresh-2', 'expires_in_seconds': 900});
      }
      return request.headers['Authorization'] == 'Bearer neuf' ? (200, {}) : (401, {});
    });
    final client = buildClient(adapter);

    await Future.wait([client.dio.get<void>('/a'), client.dio.get<void>('/b'), client.dio.get<void>('/c')]);

    expect(adapter.requests.where((r) => r.path == '/v1/auth/refresh'), hasLength(1));
  });

  test('si le serveur refuse le renouvellement, efface les jetons et prévient l\'app', () async {
    final adapter = FakeAdapter(
      (_) async => (
        401,
        {
          'error': {'code': 'invalid_token'},
        },
      ),
    );

    await expectLater(buildClient(adapter).dio.get<void>('/v1/me'), throwsA(anything));

    expect(await storage.read(), isNull);
    expect(sessionExpiredCalls, 1);
  });
}
