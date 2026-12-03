package com.skullguardian.client;

import com.skullguardian.SkullGuardianMod;
import net.minecraftforge.api.distmarker.Dist;
import net.minecraftforge.client.event.ClientPlayerNetworkEvent;
import net.minecraftforge.client.event.RegisterGuiOverlaysEvent;
import net.minecraftforge.eventbus.api.SubscribeEvent;
import net.minecraftforge.fml.common.Mod;

public final class ClientSetup {

    @Mod.EventBusSubscriber(modid = SkullGuardianMod.MOD_ID, bus = Mod.EventBusSubscriber.Bus.MOD, value = Dist.CLIENT)
    public static final class ModBus {
        @SubscribeEvent
        public static void registerOverlays(RegisterGuiOverlaysEvent event) {
            event.registerAboveAll("animation", (gui, graphics, partialTick, width, height) ->
                    ClientAnimation.render(graphics, width, height));
        }
    }

    @Mod.EventBusSubscriber(modid = SkullGuardianMod.MOD_ID, bus = Mod.EventBusSubscriber.Bus.FORGE, value = Dist.CLIENT)
    public static final class ForgeBus {
        @SubscribeEvent
        public static void onLogout(ClientPlayerNetworkEvent.LoggingOut event) {
            ClientAnimation.stop();
        }
    }

    private ClientSetup() {
    }
}
