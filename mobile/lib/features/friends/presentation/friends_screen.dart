import 'package:flutter/material.dart';

import '../../../core/models/friend.dart';
import '../../../core/network/api_exception.dart';
import '../../../core/theme/app_theme.dart';
import '../../../core/theme/gh_shape.dart';
import '../../../shared/widgets/back_to_home_button.dart';
import '../../../shared/widgets/empty_state.dart';
import '../../../shared/widgets/gh_text_field.dart';
import '../../notifications/presentation/notification_bell.dart';
import '../state/friends_controller.dart';
import '../state/friends_scope.dart';
import 'friend_library_screen.dart';

/// Aba "Amigos": adiciona por username, responde pedidos e visita a biblioteca
/// de um amigo.
class FriendsScreen extends StatefulWidget {
  const FriendsScreen({super.key, this.onBack});

  /// Seta de voltar para a Home (a aba fica fora da Home).
  final VoidCallback? onBack;

  @override
  State<FriendsScreen> createState() => _FriendsScreenState();
}

class _FriendsScreenState extends State<FriendsScreen> {
  final TextEditingController _username = TextEditingController();
  bool _sending = false;
  String? _formError;

  @override
  void dispose() {
    _username.dispose();
    super.dispose();
  }

  void _snack(String message) {
    ScaffoldMessenger.of(context)
      ..hideCurrentSnackBar()
      ..showSnackBar(SnackBar(content: Text(message)));
  }

  Future<void> _send(FriendsController controller) async {
    final String username = _username.text.trim();
    if (username.isEmpty) {
      setState(() => _formError = 'Informe o username do seu amigo.');
      return;
    }
    setState(() {
      _sending = true;
      _formError = null;
    });
    try {
      await controller.sendRequest(username);
      if (!mounted) return;
      _username.clear();
      FocusScope.of(context).unfocus();
      _snack('Pedido de amizade enviado.');
    } on ApiException catch (error) {
      if (mounted) setState(() => _formError = error.message);
    } finally {
      if (mounted) setState(() => _sending = false);
    }
  }

  Future<void> _accept(
    FriendsController controller,
    FriendRequest request,
  ) async {
    try {
      await controller.accept(request);
      if (mounted) _snack('${request.user.displayName} agora é seu amigo.');
    } on ApiException catch (error) {
      if (mounted) _snack(error.message);
    }
  }

  Future<void> _reject(
    FriendsController controller,
    FriendRequest request,
  ) async {
    try {
      await controller.reject(request);
    } on ApiException catch (error) {
      if (mounted) _snack(error.message);
    }
  }

  Future<void> _remove(FriendsController controller, Friend friend) async {
    final bool? confirmed = await showDialog<bool>(
      context: context,
      builder: (BuildContext context) => AlertDialog(
        title: Text('Remover ${friend.displayName}?'),
        content: Text(
          'Vocês deixarão de ver a biblioteca um do outro. Vocês podem voltar a '
          'ser amigos enviando um novo pedido.',
          style: TextStyle(color: AppColors.textMuted, fontSize: 14, height: 1.4),
        ),
        actions: <Widget>[
          TextButton(
            onPressed: () => Navigator.of(context).pop(false),
            child: const Text('Cancelar'),
          ),
          FilledButton(
            onPressed: () => Navigator.of(context).pop(true),
            child: const Text('Remover'),
          ),
        ],
      ),
    );
    if (confirmed != true || !mounted) return;

    try {
      await controller.remove(friend);
      if (mounted) _snack('${friend.displayName} não é mais seu amigo.');
    } on ApiException catch (error) {
      if (mounted) _snack(error.message);
    }
  }

  void _openLibrary(Friend friend) {
    Navigator.of(context).push(
      MaterialPageRoute<void>(
        builder: (_) => FriendLibraryScreen(friend: friend),
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    final FriendsController controller = FriendsScope.of(context);

    return Scaffold(
      appBar: AppBar(
        leading: widget.onBack == null
            ? null
            : BackToHomeButton(onPressed: widget.onBack!),
        title: const Text('Amigos'),
        actions: const <Widget>[NotificationBell()],
      ),
      body: SafeArea(
        child: ListenableBuilder(
          listenable: controller,
          builder: (BuildContext context, _) {
            switch (controller.status) {
              case FriendsStatus.loading:
                if (controller.friends.isEmpty &&
                    controller.incoming.isEmpty &&
                    controller.outgoing.isEmpty) {
                  return const Center(child: CircularProgressIndicator());
                }
                return _body(controller);
              case FriendsStatus.error:
                return ListView(
                  padding: const EdgeInsets.fromLTRB(20, 16, 20, 24),
                  children: <Widget>[
                    EmptyState(
                      icon: Icons.cloud_off_outlined,
                      title: 'Não foi possível carregar seus amigos',
                      message: controller.errorMessage,
                      action: FilledButton.icon(
                        onPressed: controller.refresh,
                        icon: const Icon(Icons.refresh, size: 18),
                        label: const Text('Tentar novamente'),
                      ),
                    ),
                  ],
                );
              case FriendsStatus.loaded:
                return _body(controller);
            }
          },
        ),
      ),
    );
  }

  Widget _body(FriendsController controller) {
    final List<FriendRequest> incoming = controller.incoming;
    final List<FriendRequest> outgoing = controller.outgoing;
    final List<Friend> friends = controller.friends;

    return RefreshIndicator(
      onRefresh: controller.refresh,
      child: ListView(
        physics: const AlwaysScrollableScrollPhysics(),
        padding: const EdgeInsets.fromLTRB(20, 12, 20, 28),
        children: <Widget>[
          Text(
            'Adicione amigos pelo username da conta DetoNOTE deles. Sendo '
            'amigos, vocês veem a biblioteca um do outro (status e progresso).',
            style: TextStyle(color: AppColors.textMuted, fontSize: 12, height: 1.45),
          ),
          const SizedBox(height: 16),
          _AddFriendCard(
            username: _username,
            error: _formError,
            busy: _sending,
            onSubmit: () => _send(controller),
          ),
          if (incoming.isNotEmpty) ...<Widget>[
            const SizedBox(height: 24),
            _SectionTitle('Pedidos recebidos'),
            const SizedBox(height: 8),
            ...incoming.map(
              (FriendRequest request) => Padding(
                padding: const EdgeInsets.only(bottom: 10),
                child: _RequestCard(
                  request: request,
                  onAccept: () => _accept(controller, request),
                  onReject: () => _reject(controller, request),
                ),
              ),
            ),
          ],
          if (outgoing.isNotEmpty) ...<Widget>[
            const SizedBox(height: 24),
            _SectionTitle('Pedidos enviados'),
            const SizedBox(height: 8),
            ...outgoing.map(
              (FriendRequest request) => Padding(
                padding: const EdgeInsets.only(bottom: 10),
                child: _OutgoingCard(request: request),
              ),
            ),
          ],
          const SizedBox(height: 24),
          _SectionTitle('Meus amigos'),
          const SizedBox(height: 8),
          if (friends.isEmpty)
            EmptyState(
              icon: Icons.group_outlined,
              title: 'Você ainda não tem amigos por aqui',
              message: 'Envie um pedido pelo username acima para começar.',
            )
          else
            ...friends.map(
              (Friend friend) => Padding(
                padding: const EdgeInsets.only(bottom: 10),
                child: _FriendCard(
                  friend: friend,
                  onOpen: () => _openLibrary(friend),
                  onRemove: () => _remove(controller, friend),
                ),
              ),
            ),
        ],
      ),
    );
  }
}

class _SectionTitle extends StatelessWidget {
  const _SectionTitle(this.text);

  final String text;

  @override
  Widget build(BuildContext context) {
    return Text(
      text.toUpperCase(),
      style: GhFonts.labelStyle(color: AppColors.textMuted),
    );
  }
}

class _Avatar extends StatelessWidget {
  const _Avatar({required this.initials});

  final String initials;

  @override
  Widget build(BuildContext context) {
    return Container(
      width: 40,
      height: 40,
      alignment: Alignment.center,
      decoration: ShapeDecoration(
        gradient: LinearGradient(
          colors: <Color>[AppColors.brand, AppColors.brandDeep],
          begin: Alignment.topLeft,
          end: Alignment.bottomRight,
        ),
        shape: GhShapes.small(),
      ),
      child: Text(
        initials,
        style: GhFonts.labelStyle(
          color: AppColors.onBrand,
          size: 14,
          weight: FontWeight.w700,
        ),
      ),
    );
  }
}

class _Shell extends StatelessWidget {
  const _Shell({required this.child});

  final Widget child;

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.all(14),
      decoration: ShapeDecoration(
        color: AppColors.surface,
        shape: GhShapes.card(border: AppColors.border),
      ),
      child: child,
    );
  }
}

class _AddFriendCard extends StatelessWidget {
  const _AddFriendCard({
    required this.username,
    required this.error,
    required this.busy,
    required this.onSubmit,
  });

  final TextEditingController username;
  final String? error;
  final bool busy;
  final VoidCallback onSubmit;

  @override
  Widget build(BuildContext context) {
    return _Shell(
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: <Widget>[
          Text('ADICIONAR AMIGO', style: GhFonts.labelStyle(color: AppColors.textMuted)),
          const SizedBox(height: 10),
          GhTextField(
            label: 'Username do amigo',
            hint: 'nome.de.usuario',
            controller: username,
            enabled: !busy,
            textInputAction: TextInputAction.send,
            errorText: error,
            onSubmitted: (_) => onSubmit(),
          ),
          const SizedBox(height: 14),
          SizedBox(
            width: double.infinity,
            child: FilledButton.icon(
              onPressed: busy ? null : onSubmit,
              icon: busy
                  ? SizedBox(
                      width: 16,
                      height: 16,
                      child: CircularProgressIndicator(
                        strokeWidth: 2,
                        color: AppColors.onBrand,
                      ),
                    )
                  : const Icon(Icons.person_add_alt_1, size: 18),
              label: const Text('Enviar pedido'),
            ),
          ),
        ],
      ),
    );
  }
}

class _RequestCard extends StatelessWidget {
  const _RequestCard({
    required this.request,
    required this.onAccept,
    required this.onReject,
  });

  final FriendRequest request;
  final VoidCallback onAccept;
  final VoidCallback onReject;

  @override
  Widget build(BuildContext context) {
    return _Shell(
      child: Row(
        children: <Widget>[
          _Avatar(initials: request.user.initials),
          const SizedBox(width: 12),
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: <Widget>[
                Text(
                  request.user.displayName,
                  style: TextStyle(
                    color: AppColors.textPrimary,
                    fontSize: 14,
                    fontWeight: FontWeight.w600,
                  ),
                ),
                const SizedBox(height: 2),
                Text(
                  'Quer ser seu amigo',
                  maxLines: 1,
                  overflow: TextOverflow.ellipsis,
                  style: TextStyle(color: AppColors.textMuted, fontSize: 12),
                ),
              ],
            ),
          ),
          const SizedBox(width: 8),
          TextButton(
            onPressed: onReject,
            style: TextButton.styleFrom(foregroundColor: AppColors.textMuted),
            child: const Text('Recusar'),
          ),
          const SizedBox(width: 4),
          FilledButton(
            onPressed: onAccept,
            style: FilledButton.styleFrom(
              padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 10),
            ),
            child: const Text('Aceitar'),
          ),
        ],
      ),
    );
  }
}

class _OutgoingCard extends StatelessWidget {
  const _OutgoingCard({required this.request});

  final FriendRequest request;

  @override
  Widget build(BuildContext context) {
    return _Shell(
      child: Row(
        children: <Widget>[
          _Avatar(initials: request.user.initials),
          const SizedBox(width: 12),
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: <Widget>[
                Text(
                  request.user.displayName,
                  style: TextStyle(
                    color: AppColors.textPrimary,
                    fontSize: 14,
                    fontWeight: FontWeight.w600,
                  ),
                ),
                const SizedBox(height: 2),
                Text(
                  'Pedido enviado',
                  maxLines: 1,
                  overflow: TextOverflow.ellipsis,
                  style: TextStyle(color: AppColors.textMuted, fontSize: 12),
                ),
              ],
            ),
          ),
          const SizedBox(width: 8),
          Text(
            'AGUARDANDO',
            style: GhFonts.labelStyle(color: AppColors.textMuted, size: 9),
          ),
        ],
      ),
    );
  }
}

class _FriendCard extends StatelessWidget {
  const _FriendCard({
    required this.friend,
    required this.onOpen,
    required this.onRemove,
  });

  final Friend friend;
  final VoidCallback onOpen;
  final VoidCallback onRemove;

  @override
  Widget build(BuildContext context) {
    return Material(
      color: AppColors.surface,
      shape: GhShapes.card(border: AppColors.border),
      clipBehavior: Clip.antiAlias,
      child: InkWell(
        onTap: onOpen,
        child: Padding(
          padding: const EdgeInsets.all(14),
          child: Row(
            children: <Widget>[
              _Avatar(initials: friend.initials),
              const SizedBox(width: 12),
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: <Widget>[
                    Text(
                      friend.displayName,
                      maxLines: 1,
                      overflow: TextOverflow.ellipsis,
                      style: TextStyle(
                        color: AppColors.textPrimary,
                        fontSize: 14,
                        fontWeight: FontWeight.w600,
                      ),
                    ),
                    const SizedBox(height: 2),
                    Text(
                      'Ver biblioteca',
                      maxLines: 1,
                      overflow: TextOverflow.ellipsis,
                      style: TextStyle(color: AppColors.textMuted, fontSize: 12),
                    ),
                  ],
                ),
              ),
              const SizedBox(width: 8),
              IconButton(
                tooltip: 'Ver biblioteca',
                onPressed: onOpen,
                icon: Icon(Icons.menu_book_outlined, color: AppColors.brandSoft),
              ),
              IconButton(
                tooltip: 'Remover amigo',
                onPressed: onRemove,
                icon: Icon(Icons.person_remove_outlined, color: AppColors.textMuted),
              ),
            ],
          ),
        ),
      ),
    );
  }
}
