import 'package:flutter/material.dart';
import 'package:url_launcher/url_launcher.dart';

import '../../../core/models/catalog.dart';
import '../../../core/models/library.dart';
import '../../../core/network/api_exception.dart';
import '../../../core/theme/app_theme.dart';
import '../../../core/theme/gh_shape.dart';
import '../../../shared/widgets/bought_toggle.dart';
import '../../../shared/widgets/platform_badge.dart';
import '../../../shared/widgets/progress_milestone.dart';
import '../state/library_controller.dart';

/// Abre a folha de edicao de um item da biblioteca.
Future<void> showLibraryEntrySheet(
  BuildContext context,
  LibraryController controller,
  LibraryEntry entry,
) {
  return showModalBottomSheet<void>(
    context: context,
    isScrollControlled: true,
    useSafeArea: true,
    constraints: BoxConstraints(
      maxHeight: MediaQuery.sizeOf(context).height * 0.9,
    ),
    builder: (BuildContext context) =>
        _LibraryEntrySheet(controller: controller, entry: entry),
  );
}

class _LibraryEntrySheet extends StatefulWidget {
  const _LibraryEntrySheet({required this.controller, required this.entry});

  final LibraryController controller;
  final LibraryEntry entry;

  @override
  State<_LibraryEntrySheet> createState() => _LibraryEntrySheetState();
}

class _LibraryEntrySheetState extends State<_LibraryEntrySheet> {
  late GameStatus _status = widget.entry.status;
  late ProgressStage _stage = ProgressStage.fromValue(widget.entry.progress);
  late Priority? _priority = widget.entry.priority;
  late bool _platinum = widget.entry.platinumAchieved;
  late bool _purchased = widget.entry.purchased;
  late final TextEditingController _note = TextEditingController(
    text: widget.entry.privateNote ?? '',
  );
  bool _saving = false;

  /// A lista de desejo nao tem progresso: o seletor de marcos fica travado.
  bool get _lockedByWishlist => _status == GameStatus.wantToPlay;

  @override
  void dispose() {
    _note.dispose();
    super.dispose();
  }

  void _showMessage(String message) {
    ScaffoldMessenger.of(context)
      ..hideCurrentSnackBar()
      ..showSnackBar(SnackBar(content: Text(message)));
  }

  /// "Zerado" e "Concluído" sao o mesmo estado, entao andam juntos.
  void _setStage(ProgressStage stage) {
    setState(() {
      _stage = stage;
      if (stage == ProgressStage.done) {
        _status = GameStatus.completed;
      } else if (_status == GameStatus.completed) {
        _status = GameStatus.playing;
      } else if (_status == GameStatus.wantToPlay &&
          stage != ProgressStage.notStarted) {
        _status = GameStatus.playing;
      }
    });
  }

  void _setStatus(GameStatus status) {
    setState(() {
      _status = status;
      if (status == GameStatus.completed) {
        _stage = ProgressStage.done;
      } else if (status == GameStatus.wantToPlay) {
        _stage = ProgressStage.notStarted;
      }
    });
  }

  /// "Comprado" na lista de desejo entra na fila, igual a regra do backend.
  /// Quem ja saiu da lista de desejo mantem o status atual.
  void _setPurchased(bool value) {
    setState(() {
      _purchased = value;
      if (value && _status == GameStatus.wantToPlay) {
        _status = GameStatus.backlog;
      }
    });
  }

  Future<void> _save() async {
    setState(() => _saving = true);
    try {
      await widget.controller.update(widget.entry.game.id, <String, dynamic>{
        'status': _status.value,
        'progress': _stage.value,
        'priority': _priority?.value,
        'platinum_achieved': _platinum,
        'purchased': _purchased,
        'private_note': _note.text.trim().isEmpty ? null : _note.text.trim(),
      });
      if (!mounted) return;
      Navigator.of(context).pop();
      _showMessage('Biblioteca atualizada.');
    } on ApiException catch (error) {
      if (!mounted) return;
      setState(() => _saving = false);
      _showMessage(error.message);
    }
  }

  Future<void> _remove() async {
    final bool? confirmed = await showDialog<bool>(
      context: context,
      builder: (BuildContext context) => AlertDialog(
        title: const Text('Remover da biblioteca?'),
        content: Text(
          '"${widget.entry.game.title}" será removido da sua lista.',
        ),
        actions: <Widget>[
          TextButton(
            onPressed: () => Navigator.of(context).pop(false),
            child: const Text('Cancelar'),
          ),
          FilledButton(
            style: FilledButton.styleFrom(
              backgroundColor: AppColors.danger,
              foregroundColor: AppColors.onBrand,
            ),
            onPressed: () => Navigator.of(context).pop(true),
            child: const Text('Remover'),
          ),
        ],
      ),
    );
    if (confirmed != true) return;

    setState(() => _saving = true);
    try {
      await widget.controller.remove(widget.entry.game.id);
      if (!mounted) return;
      Navigator.of(context).pop();
      _showMessage('Jogo removido da biblioteca.');
    } on ApiException catch (error) {
      if (!mounted) return;
      setState(() => _saving = false);
      _showMessage(error.message);
    }
  }

  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: EdgeInsets.only(
        bottom: MediaQuery.of(context).viewInsets.bottom,
      ),
      child: SingleChildScrollView(
        padding: const EdgeInsets.fromLTRB(20, 12, 20, 24),
        child: Column(
          mainAxisSize: MainAxisSize.min,
          crossAxisAlignment: CrossAxisAlignment.start,
          children: <Widget>[
            Center(
              child: Container(
                width: 40,
                height: 4,
                decoration: BoxDecoration(
                  color: AppColors.border,
                  borderRadius: BorderRadius.circular(2),
                ),
              ),
            ),
            const SizedBox(height: 16),
            Text(
              widget.entry.game.title,
              style: TextStyle(
                color: AppColors.textPrimary,
                fontSize: 18,
                fontWeight: FontWeight.w700,
              ),
            ),
            const SizedBox(height: 20),
            const _Label('Status'),
            const SizedBox(height: 8),
            DropdownButtonFormField<GameStatus>(
              // A chave segue o status: escolher "Zerado" no seletor de marcos
              // muda o status, e um FormField so le `initialValue` ao ser criado.
              key: ValueKey<GameStatus>(_status),
              initialValue: _status,
              dropdownColor: AppColors.surfaceHigh,
              icon: Icon(Icons.expand_more, color: AppColors.textMuted),
              style: TextStyle(color: AppColors.textPrimary, fontSize: 14),
              items: GameStatus.values
                  .map(
                    (GameStatus status) => DropdownMenuItem<GameStatus>(
                      value: status,
                      child: Text(status.label),
                    ),
                  )
                  .toList(growable: false),
              onChanged: (GameStatus? value) {
                if (value != null) _setStatus(value);
              },
            ),
            const SizedBox(height: 20),
            const _Label('Progresso'),
            const SizedBox(height: 8),
            Row(
              children: <Widget>[
                Expanded(child: GhProgressTrack(stage: _stage, height: 12)),
                const SizedBox(width: 10),
                Text(
                  '${_stage.value}%',
                  style: GhFonts.labelStyle(
                    color: AppColors.brandSoft,
                    size: 12,
                    spacing: 0.5,
                    weight: FontWeight.w700,
                  ),
                ),
              ],
            ),
            const SizedBox(height: 5),
            Text(
              _lockedByWishlist
                  ? 'TOQUE EM UM MARCO PARA COMEÇAR'
                  : '${_stage.upperLabel} · ${_stage.value}% CONCLUÍDO',
              style: GhFonts.labelStyle(
                color: AppColors.textMuted,
                size: 10,
                spacing: 0.8,
              ),
            ),
            const SizedBox(height: 10),
            GhStagePicker(value: _stage, onChanged: _saving ? null : _setStage),
            const SizedBox(height: 14),
            _PlatinumPanel(
              value: _platinum,
              onChanged: (bool value) => setState(() => _platinum = value),
            ),
            const SizedBox(height: 20),
            const _Label('Prioridade'),
            const SizedBox(height: 8),
            Wrap(
              spacing: 8,
              runSpacing: 8,
              children: <Widget>[
                _PriorityChip(
                  label: 'Sem prioridade',
                  selected: _priority == null,
                  onTap: () => setState(() => _priority = null),
                ),
                ...Priority.values.map(
                  (Priority priority) => _PriorityChip(
                    label: priority.label,
                    selected: _priority == priority,
                    onTap: () => setState(() => _priority = priority),
                  ),
                ),
              ],
            ),
            const SizedBox(height: 20),
            const _Label('Anotação privada'),
            const SizedBox(height: 8),
            TextField(
              controller: _note,
              maxLines: 3,
              maxLength: 1000,
              style: TextStyle(color: AppColors.textPrimary, fontSize: 14),
              cursorColor: AppColors.brandSoft,
              // Contador em pt-BR (o padrao do Flutter aparece em ingles).
              buildCounter: (
                BuildContext context, {
                required int currentLength,
                required int? maxLength,
                required bool isFocused,
              }) => Text(
                '$currentLength/$maxLength',
                style: TextStyle(color: AppColors.textMuted, fontSize: 11),
              ),
              decoration: const InputDecoration(
                hintText: 'Ex.: onde parei, build usada, dicas...',
              ),
            ),
            const SizedBox(height: 20),
            _BuySection(
              offers: widget.entry.game.offers,
              purchased: _purchased,
              onPurchasedChanged: _setPurchased,
            ),
            const SizedBox(height: 8),
            Row(
              children: <Widget>[
                TextButton.icon(
                  onPressed: _saving ? null : _remove,
                  icon: const Icon(Icons.delete_outline, size: 18),
                  style: TextButton.styleFrom(
                    foregroundColor: AppColors.danger,
                  ),
                  label: const Text('Remover'),
                ),
                const Spacer(),
                FilledButton(
                  onPressed: _saving ? null : _save,
                  child: _saving
                      ? const SizedBox(
                          width: 18,
                          height: 18,
                          child: CircularProgressIndicator(strokeWidth: 2),
                        )
                      : const Text('Salvar'),
                ),
              ],
            ),
          ],
        ),
      ),
    );
  }
}

/// "Onde comprar" fica disponivel em qualquer status. O check "Comprado"
/// apenas esconde os links (o jogador pode marcar e desmarcar quando quiser).
class _BuySection extends StatelessWidget {
  const _BuySection({
    required this.offers,
    required this.purchased,
    required this.onPurchasedChanged,
  });

  final List<Offer> offers;
  final bool purchased;
  final ValueChanged<bool> onPurchasedChanged;

  @override
  Widget build(BuildContext context) {
    final List<Offer> sortedOffers = offers.toList()
      ..sort((Offer a, Offer b) {
        final bool aHasPrice = a.priceCents != null;
        final bool bHasPrice = b.priceCents != null;
        if (aHasPrice != bHasPrice) return aHasPrice ? -1 : 1;
        final int byPrice = (a.priceCents ?? 0).compareTo(b.priceCents ?? 0);
        return byPrice != 0
            ? byPrice
            : a.store.toLowerCase().compareTo(b.store.toLowerCase());
      });

    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: <Widget>[
        Row(
          children: <Widget>[
            const _Label('Onde comprar'),
            const Spacer(),
            BoughtCheckbox(value: purchased, onChanged: onPurchasedChanged),
          ],
        ),
        const SizedBox(height: 8),
        if (purchased)
          const BoughtNotice()
        else if (sortedOffers.isEmpty)
          Text(
            'Nenhum link de compra disponível no momento.',
            style: TextStyle(color: AppColors.textMuted, fontSize: 12),
          )
        else
          ...sortedOffers.map((Offer offer) => _OfferTile(offer: offer)),
      ],
    );
  }
}

/// Uma loja parceira com o botao que abre o link de compra.
class _OfferTile extends StatelessWidget {
  const _OfferTile({required this.offer});

  final Offer offer;

  Future<void> _openStore(BuildContext context) async {
    final ScaffoldMessengerState messenger = ScaffoldMessenger.of(context);
    final Uri? uri = Uri.tryParse(offer.url);
    if (uri == null || !uri.hasScheme) {
      messenger
        ..hideCurrentSnackBar()
        ..showSnackBar(
          const SnackBar(content: Text('Link da loja indisponível.')),
        );
      return;
    }

    final bool launched = await launchUrl(
      uri,
      mode: LaunchMode.externalApplication,
    );
    if (!launched) {
      messenger
        ..hideCurrentSnackBar()
        ..showSnackBar(
          const SnackBar(content: Text('Não foi possível abrir a loja.')),
        );
    }
  }

  @override
  Widget build(BuildContext context) {
    final List<String> details = <String>[
      offer.priceLabel.isNotEmpty ? offer.priceLabel : 'Ver preço na loja',
      if (offer.edition != null && offer.edition!.isNotEmpty) offer.edition!,
    ];

    return Container(
      margin: const EdgeInsets.only(bottom: 8),
      padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 10),
      decoration: ShapeDecoration(
        color: AppColors.surfaceHigh,
        shape: GhShapes.small(border: AppColors.border),
      ),
      child: Row(
        children: <Widget>[
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: <Widget>[
                Row(
                  children: <Widget>[
                    Flexible(
                      child: Text(
                        offer.store,
                        maxLines: 1,
                        overflow: TextOverflow.ellipsis,
                        style: TextStyle(
                          color: AppColors.textPrimary,
                          fontSize: 13,
                          fontWeight: FontWeight.w600,
                        ),
                      ),
                    ),
                    if (offer.platform != null) ...<Widget>[
                      const SizedBox(width: 8),
                      Flexible(child: PlatformBadge(name: offer.platform!.name)),
                    ],
                  ],
                ),
                const SizedBox(height: 3),
                Text(
                  details.join(' · '),
                  style: GhFonts.labelStyle(
                    color: AppColors.textMuted,
                    size: 10,
                  ),
                ),
              ],
            ),
          ),
          const SizedBox(width: 8),
          FilledButton(
            onPressed: () => _openStore(context),
            style: FilledButton.styleFrom(
              padding: const EdgeInsets.symmetric(horizontal: 12),
              minimumSize: const Size(0, 40),
            ),
            child: const Text('Comprar'),
          ),
        ],
      ),
    );
  }
}

/// Painel da platina: marco separado, com peso visual proprio (nao e progresso).
class _PlatinumPanel extends StatelessWidget {
  const _PlatinumPanel({required this.value, required this.onChanged});

  final bool value;
  final ValueChanged<bool> onChanged;

  @override
  Widget build(BuildContext context) {
    final Color border = value
        ? AppColors.warning.withValues(alpha: 0.6)
        : AppColors.borderStrong;
    final Color fill = value
        ? AppColors.warning.withValues(alpha: 0.12)
        : AppColors.surfaceHigh;

    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 13, vertical: 4),
      decoration: ShapeDecoration(
        color: fill,
        shape: GhShapes.card(border: border),
      ),
      child: Row(
        children: <Widget>[
          Expanded(
            child: Column(
              mainAxisSize: MainAxisSize.min,
              crossAxisAlignment: CrossAxisAlignment.start,
              children: <Widget>[
                Text(
                  '◆ PLATINA',
                  style: GhFonts.labelStyle(
                    color: value ? AppColors.warning : AppColors.textPrimary,
                    size: 11,
                    spacing: 0.8,
                    weight: FontWeight.w700,
                  ),
                ),
                const SizedBox(height: 2),
                Text(
                  'Marco separado — não é progresso',
                  style: TextStyle(color: AppColors.textMuted, fontSize: 11),
                ),
              ],
            ),
          ),
          Switch(value: value, onChanged: onChanged),
        ],
      ),
    );
  }
}

class _Label extends StatelessWidget {
  const _Label(this.text);

  final String text;

  @override
  Widget build(BuildContext context) {
    return Text(
      text.toUpperCase(),
      style: GhFonts.labelStyle(color: AppColors.textMuted),
    );
  }
}

class _PriorityChip extends StatelessWidget {
  const _PriorityChip({
    required this.label,
    required this.selected,
    required this.onTap,
  });

  final String label;
  final bool selected;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    return ChoiceChip(
      label: Text(label),
      selected: selected,
      onSelected: (_) => onTap(),
      showCheckmark: false,
      labelStyle: GhFonts.labelStyle(
        color: selected ? AppColors.onBrand : AppColors.textMuted,
        size: 11,
        spacing: 0.6,
        weight: FontWeight.w600,
      ),
      backgroundColor: AppColors.surfaceHigh,
      selectedColor: AppColors.brand,
      side: BorderSide(color: selected ? AppColors.brand : AppColors.border),
      shape: GhShapes.small(
        border: selected ? AppColors.brand : AppColors.border,
      ),
    );
  }
}
