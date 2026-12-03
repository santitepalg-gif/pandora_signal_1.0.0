package com.skullguardian;

import net.minecraft.resources.ResourceLocation;
import net.minecraft.server.level.ServerPlayer;
import net.minecraftforge.network.NetworkRegistry;
import net.minecraftforge.network.PacketDistributor;
import net.minecraftforge.network.simple.SimpleChannel;

import java.util.Collection;

public final class ModNetwork {
    private static final String PROTOCOL = "1";

    // Acepta cualquier version / ausencia del mod en el otro lado, para que el mod sea opcional en los clientes.
    public static final SimpleChannel CHANNEL = NetworkRegistry.ChannelBuilder
            .named(new ResourceLocation(SkullGuardianMod.MOD_ID, "main"))
            .networkProtocolVersion(() -> PROTOCOL)
            .clientAcceptedVersions(v -> true)
            .serverAcceptedVersions(v -> true)
            .simpleChannel();

    public static void register() {
        CHANNEL.registerMessage(0, PlayAnimationPacket.class,
                PlayAnimationPacket::encode, PlayAnimationPacket::decode, PlayAnimationPacket::handle);
    }

    /** Envia la animacion a los jugadores indicados que tengan el mod instalado. Devuelve cuantos la recibieron. */
    public static int play(Collection<ServerPlayer> players) {
        return play(players, PlayAnimationPacket.MODE_GUARDIAN);
    }

    /** Igual que play(players) pero indicando que animacion (PlayAnimationPacket.MODE_*). */
    public static int play(Collection<ServerPlayer> players, int mode) {
        int sent = 0;
        for (ServerPlayer player : players) {
            if (CHANNEL.isRemotePresent(player.connection.connection)) {
                CHANNEL.send(PacketDistributor.PLAYER.with(() -> player), new PlayAnimationPacket(mode));
                sent++;
            }
        }
        return sent;
    }

    private ModNetwork() {
    }
}
