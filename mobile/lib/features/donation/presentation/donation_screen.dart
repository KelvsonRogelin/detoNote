import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:qr_flutter/qr_flutter.dart';
import 'package:url_launcher/url_launcher.dart';

import '../../../core/models/donation.dart';
import '../../../core/network/api_exception.dart';
import '../../../core/network/api_scope.dart';
import '../../../core/theme/app_theme.dart';
import '../../../core/theme/gh_shape.dart';
import '../../../shared/widgets/back_to_home_button.dart';
import '../../../shared/widgets/empty_state.dart';
import '../data/donation_repository.dart';

/// Tela "Doações": QR Code e atalho para apoiar o projeto pelo LivePix.
///
/// O link vem do backend (`GET /donations`), entao trocar a variavel
/// `DONATION_URL` no servidor muda o destino sem atualizar o app.
class DonationScreen extends StatefulWidget {
  const DonationScreen({super.key, this.repository, this.onBack});

  /// Repositorio injetavel (testes). Quando nulo, usa o [ApiClient] do app.
  final DonationRepository? repository;

  /// Seta de voltar para a Home (a aba de doações fica fora da Home).
  final VoidCallback? onBack;

  @override
  State<DonationScreen> createState() => _DonationScreenState();
}

class _DonationScreenState extends State<DonationScreen> {
  DonationRepository? _repository;
  Donation? _donation;
  bool _loading = true;
  String? _error;

  @override
  void didChangeDependencies() {
    super.didChangeDependencies();
    if (_repository == null) {
      _repository = widget.repository ?? DonationRepository(ApiScope.of(context));
      _load();
    }
  }

  Future<void> _load() async {
    setState(() {
      _loading = true;
      _error = null;
    });
    try {
      final Donation donation = await _repository!.load();
      if (!mounted) return;
      setState(() {
        _donation = donation;
        _loading = false;
      });
    } on ApiException catch (error) {
      if (!mounted) return;
      setState(() {
        _error = error.message;
        _loading = false;
      });
    }
  }

  void _message(String text) {
    ScaffoldMessenger.of(context)
      ..hideCurrentSnackBar()
      ..showSnackBar(SnackBar(content: Text(text)));
  }

  Future<void> _openLink() async {
    final String url = _donation?.url ?? '';
    final Uri? uri = Uri.tryParse(url);
    if (uri == null || url.isEmpty) {
      _message('Link de doação indisponível.');
      return;
    }
    if (!await launchUrl(uri, mode: LaunchMode.externalApplication)) {
      _message('Não foi possível abrir o LivePix.');
    }
  }

  Future<void> _copyLink() async {
    final String url = _donation?.url ?? '';
    if (url.isEmpty) return;
    await Clipboard.setData(ClipboardData(text: url));
    if (mounted) _message('Link copiado.');
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(
        leading: widget.onBack == null
            ? null
            : BackToHomeButton(onPressed: widget.onBack!),
        title: const Text('Doações'),
      ),
      body: SafeArea(child: _body()),
    );
  }

  Widget _body() {
    if (_loading) {
      return const Center(child: CircularProgressIndicator());
    }
    if (_error != null) {
      return Center(
        child: Padding(
          padding: const EdgeInsets.all(20),
          child: EmptyState(
            icon: Icons.favorite_border,
            title: 'Não foi possível carregar as doações',
            message: _error,
            action: FilledButton.icon(
              onPressed: _load,
              icon: const Icon(Icons.refresh, size: 18),
              label: const Text('Tentar novamente'),
            ),
          ),
        ),
      );
    }

    final Donation donation = _donation!;
    return RefreshIndicator(
      onRefresh: _load,
      child: ListView(
        physics: const AlwaysScrollableScrollPhysics(),
        padding: const EdgeInsets.fromLTRB(20, 8, 20, 28),
        children: <Widget>[
          _Header(),
          const SizedBox(height: 16),
          _QrCard(url: donation.url),
          const SizedBox(height: 16),
          _ActionsCard(
            url: donation.url,
            onOpen: _openLink,
            onCopy: _copyLink,
          ),
          const SizedBox(height: 16),
          _Thanks(),
        ],
      ),
    );
  }
}

class _Header extends StatelessWidget {
  const _Header();

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.all(18),
      decoration: ShapeDecoration(
        gradient: LinearGradient(
          colors: <Color>[
            AppColors.brand.withValues(alpha: 0.18),
            AppColors.surface,
          ],
          begin: Alignment.topLeft,
          end: Alignment.bottomRight,
        ),
        shape: GhShapes.card(border: AppColors.brand.withValues(alpha: 0.35)),
      ),
      child: Row(
        children: <Widget>[
          Container(
            width: 46,
            height: 46,
            alignment: Alignment.center,
            decoration: ShapeDecoration(
              color: AppColors.brand,
              shape: GhShapes.small(),
            ),
            child: Icon(Icons.favorite, color: AppColors.onBrand, size: 23),
          ),
          const SizedBox(width: 14),
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: <Widget>[
                Text(
                  'Apoie o DetoNOTE',
                  style: TextStyle(
                    color: AppColors.textPrimary,
                    fontSize: 18,
                    fontWeight: FontWeight.w700,
                  ),
                ),
                const SizedBox(height: 4),
                Text(
                  'O projeto é independente. Se ele te ajuda a zerar mais jogos, '
                  'uma doação mantém tudo funcionando.',
                  style: TextStyle(
                    color: AppColors.textMuted,
                    fontSize: 12,
                    height: 1.4,
                  ),
                ),
              ],
            ),
          ),
        ],
      ),
    );
  }
}

/// QR Code gerado no aparelho a partir do link devolvido pelo servidor.
class _QrCard extends StatelessWidget {
  const _QrCard({required this.url});

  final String url;

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.all(18),
      decoration: ShapeDecoration(
        color: AppColors.surface,
        shape: GhShapes.card(border: AppColors.border),
      ),
      child: Column(
        children: <Widget>[
          Text(
            'Doe pelo celular',
            style: TextStyle(
              color: AppColors.textPrimary,
              fontSize: 14,
              fontWeight: FontWeight.w600,
            ),
          ),
          const SizedBox(height: 4),
          Text(
            'Abra a câmera do seu celular e aponte para o código.',
            textAlign: TextAlign.center,
            style: TextStyle(color: AppColors.textMuted, fontSize: 12),
          ),
          const SizedBox(height: 16),
          if (url.isEmpty)
            Text(
              'Link de doação indisponível.',
              style: TextStyle(color: AppColors.textMuted, fontSize: 12),
            )
          else
            Container(
              padding: const EdgeInsets.all(14),
              decoration: ShapeDecoration(
                color: Colors.white,
                shape: GhShapes.small(),
              ),
              child: QrImageView(
                data: url,
                version: QrVersions.auto,
                size: 200,
                padding: EdgeInsets.zero,
                eyeStyle: const QrEyeStyle(
                  eyeShape: QrEyeShape.square,
                  color: Color(0xFF101418),
                ),
                dataModuleStyle: const QrDataModuleStyle(
                  dataModuleShape: QrDataModuleShape.square,
                  color: Color(0xFF101418),
                ),
              ),
            ),
        ],
      ),
    );
  }
}

class _ActionsCard extends StatelessWidget {
  const _ActionsCard({
    required this.url,
    required this.onOpen,
    required this.onCopy,
  });

  final String url;
  final Future<void> Function() onOpen;
  final Future<void> Function() onCopy;

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.all(18),
      decoration: ShapeDecoration(
        color: AppColors.surface,
        shape: GhShapes.card(border: AppColors.border),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: <Widget>[
          FilledButton.icon(
            onPressed: onOpen,
            icon: const Icon(Icons.favorite_border, size: 18),
            label: const Text('Doar pelo LivePix'),
          ),
          const SizedBox(height: 10),
          OutlinedButton.icon(
            onPressed: onCopy,
            icon: const Icon(Icons.link, size: 18),
            label: const Text('Copiar link'),
          ),
          if (url.isNotEmpty) ...<Widget>[
            const SizedBox(height: 12),
            Text(
              url,
              textAlign: TextAlign.center,
              style: GhFonts.labelStyle(color: AppColors.textMuted, size: 10),
            ),
          ],
        ],
      ),
    );
  }
}

class _Thanks extends StatelessWidget {
  const _Thanks();

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.all(16),
      decoration: ShapeDecoration(
        color: AppColors.surface,
        shape: GhShapes.card(border: AppColors.border),
      ),
      child: Text(
        'Obrigado por apoiar o projeto. Toda doação vai para manter o DetoNOTE '
        'no ar e em evolução.',
        style: TextStyle(color: AppColors.textMuted, fontSize: 12, height: 1.4),
      ),
    );
  }
}
