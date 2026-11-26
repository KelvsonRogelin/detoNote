import '../../../core/models/donation.dart';
import '../../../core/network/api_client.dart';

/// Le a configuracao publica de doacoes do backend.
class DonationRepository {
  DonationRepository(this._api);

  final ApiClient _api;

  Future<Donation> load() async {
    final Map<String, dynamic> json = await _api.get('/donations');
    return Donation.fromJson(json);
  }
}
