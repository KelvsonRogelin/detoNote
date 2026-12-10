import 'package:flutter/material.dart';

import '../../../core/models/app_notification.dart';
import '../../../core/navigation/app_navigation.dart';
import '../../../core/theme/app_theme.dart';
import '../state/notifications_controller.dart';
import '../state/notifications_scope.dart';

/// Sino de notificacoes do header: badge com o total nao lido e lista ao tocar.
///
/// Sem [NotificationsScope] acima, some da arvore (uso em testes isolados).
class NotificationBell extends StatelessWidget {
  const NotificationBell({super.key});

  @override
  Widget build(BuildContext context) {
    final NotificationsController? controller =
        NotificationsScope.maybeOf(context);
    if (controller == null) return const SizedBox.shrink();

    return ListenableBuilder(
      listenable: controller,
      builder: (BuildContext context, _) {
        return IconButton(
          tooltip: 'Notificações',
          onPressed: () => _openFeed(context, controller),
          icon: Badge(
            isLabelVisible: controller.unread > 0,
            label: Text('${controller.unread}'),
            backgroundColor: AppColors.accent,
            child: Icon(
              controller.unread > 0
                  ? Icons.notifications
                  : Icons.notifications_none,
            ),
          ),
        );
      },
    );
  }
}

Future<void> _openFeed(
  BuildContext context,
  NotificationsController controller,
) {
  return showModalBottomSheet<void>(
    context: context,
    isScrollControlled: true,
    useSafeArea: true,
    showDragHandle: true,
    builder: (_) => _NotificationSheet(controller: controller),
  );
}

class _NotificationSheet extends StatelessWidget {
  const _NotificationSheet({required this.controller});

  final NotificationsController controller;

  @override
  Widget build(BuildContext context) {
    return ListenableBuilder(
      listenable: controller,
      builder: (BuildContext context, _) {
        final List<AppNotification> items = controller.items;

        return Column(
          mainAxisSize: MainAxisSize.min,
          crossAxisAlignment: CrossAxisAlignment.start,
          children: <Widget>[
            Padding(
              padding: const EdgeInsets.fromLTRB(20, 0, 12, 6),
              child: Row(
                children: <Widget>[
                  Expanded(
                    child: Text(
                      'Notificações',
                      style: TextStyle(
                        color: AppColors.textPrimary,
                        fontSize: 17,
                        fontWeight: FontWeight.w600,
                      ),
                    ),
                  ),
                  if (controller.unread > 0)
                    TextButton(
                      onPressed: controller.markAllRead,
                      child: Text(
                        'Marcar todas como lidas',
                        style: TextStyle(
                          color: AppColors.brandSoft,
                          fontSize: 12,
                        ),
                      ),
                    ),
                ],
              ),
            ),
            Divider(color: AppColors.border, height: 1),
            if (controller.loading && items.isEmpty)
              const Padding(
                padding: EdgeInsets.symmetric(vertical: 48),
                child: Center(child: CircularProgressIndicator()),
              )
            else if (items.isEmpty)
              Padding(
                padding: const EdgeInsets.symmetric(vertical: 48, horizontal: 20),
                child: Center(
                  child: Text(
                    'Nada por aqui ainda.',
                    style: TextStyle(color: AppColors.textMuted, fontSize: 13),
                  ),
                ),
              )
            else
              Flexible(
                child: ListView.builder(
                  shrinkWrap: true,
                  padding: EdgeInsets.zero,
                  itemCount: items.length,
                  itemBuilder: (BuildContext context, int index) => _NotificationTile(
                    item: items[index],
                    onTap: () {
                      // Marca como lida e leva o jogador a area relacionada
                      // (amigos, desafios, suporte, biblioteca).
                      controller.markRead(items[index]);
                      AppNavigation.open(items[index].target);
                      Navigator.of(context).pop();
                    },
                  ),
                ),
              ),
          ],
        );
      },
    );
  }
}

class _NotificationTile extends StatelessWidget {
  const _NotificationTile({required this.item, required this.onTap});

  final AppNotification item;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    final bool unread = !item.read;

    return InkWell(
      onTap: onTap,
      child: Padding(
        padding: const EdgeInsets.fromLTRB(20, 14, 20, 14),
        child: Row(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: <Widget>[
            Padding(
              padding: const EdgeInsets.only(top: 6),
              child: Container(
                width: 8,
                height: 8,
                decoration: BoxDecoration(
                  color: unread ? AppColors.accent : Colors.transparent,
                  shape: BoxShape.circle,
                ),
              ),
            ),
            const SizedBox(width: 12),
            Expanded(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: <Widget>[
                  Text(
                    item.title,
                    style: TextStyle(
                      color: unread ? AppColors.textPrimary : AppColors.textMuted,
                      fontSize: 14,
                      fontWeight: unread ? FontWeight.w600 : FontWeight.w500,
                    ),
                  ),
                  const SizedBox(height: 3),
                  Text(
                    item.body,
                    style: TextStyle(
                      color: AppColors.textMuted,
                      fontSize: 12,
                      height: 1.35,
                    ),
                  ),
                  const SizedBox(height: 6),
                  Text(
                    item.typeLabel.toUpperCase(),
                    style: GhFonts.labelStyle(
                      color: AppColors.textMuted.withValues(alpha: 0.7),
                      size: 9,
                      spacing: 0.8,
                    ),
                  ),
                ],
              ),
            ),
          ],
        ),
      ),
    );
  }
}
