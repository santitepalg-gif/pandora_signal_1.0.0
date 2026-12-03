package com.skullguardian;

import net.minecraft.server.MinecraftServer;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.world.level.GameType;
import net.minecraftforge.event.entity.player.PlayerEvent;
import net.minecraftforge.eventbus.api.EventPriority;
import net.minecraftforge.eventbus.api.SubscribeEvent;
import net.minecraftforge.fml.common.Mod;

import java.util.ArrayList;
import java.util.List;

@Mod.EventBusSubscriber(modid = SkullGuardianMod.MOD_ID)
public final class SpectatorHandler {
    private static int lastTick = -1;

    // LOWEST + sin receiveCanceled: si otro mod cancela el cambio de modo, no se reproduce nada.
    @SubscribeEvent(priority = EventPriority.LOWEST)
    public static void onChangeGameMode(PlayerEvent.PlayerChangeGameModeEvent event) {
        if (event.getNewGameMode() != GameType.SPECTATOR || event.getCurrentGameMode() == GameType.SPECTATOR) {
            return;
        }
        if (!(event.getEntity() instanceof ServerPlayer player)) {
            return;
        }
        MinecraftServer server = player.getServer();
        if (server == null) {
            return;
        }

        int now = server.getTickCount();
        if (now < lastTick) {
            lastTick = -1; // el servidor se reinicio
        }
        int cooldown = SGConfig.COOLDOWN_SECONDS.get() * 20;
        if (cooldown > 0 && lastTick >= 0 && now - lastTick < cooldown) {
            return;
        }
        lastTick = now;

        List<ServerPlayer> targets = new ArrayList<>();
        if (SGConfig.PLAY_FOR_EVERYONE.get()) {
            for (ServerPlayer other : server.getPlayerList().getPlayers()) {
                if (other != player || SGConfig.INCLUDE_TRIGGERING_PLAYER.get()) {
                    targets.add(other);
                }
            }
        } else {
            targets.add(player);
        }
        ModNetwork.play(targets);
    }

    private SpectatorHandler() {
    }
}
