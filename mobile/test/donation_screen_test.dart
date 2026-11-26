import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:qr_flutter/qr_flutter.dart';

import 'package:gamehub_mobile/core/models/donation.dart';
import 'package:gamehub_mobile/core/network/api_client.dart';
import 'package:gamehub_mobile/core/theme/app_theme.dart';
import 'package:gamehub_mobile/features/donation/data/donation_repository.dart';
import 'package:gamehub_mobile/features/donation/presentation/donation_screen.dart';

void main() {
  testWidgets('doacoes mostram o QR Code e o link do LivePix', (
    WidgetTester tester,
  ) async {
    await tester.pumpWidget(
      MaterialApp(
        theme: AppTheme.dark(),
        home: DonationScreen(
          repository: _FakeDonationRepository(
            const Donation(
              url: 'https://livepix.gg/detonote',
              widgetUrl: 'https://widget.livepix.gg/embed/abc',
            ),
          ),
        ),
      ),
    );
    await tester.pumpAndSettle();

    expect(find.text('Apoie o DetoNOTE'), findsOneWidget);
    expect(find.byType(QrImageView), findsOneWidget);
    expect(find.text('Doar pelo LivePix'), findsOneWidget);
    expect(find.text('https://livepix.gg/detonote'), findsOneWidget);
    expect(tester.takeException(), isNull);
  });
}

class _FakeDonationRepository extends DonationRepository {
  _FakeDonationRepository(this._donation)
      : super(ApiClient(baseUrl: 'http://127.0.0.1'));

  final Donation _donation;

  @override
  Future<Donation> load() async => _donation;
}
