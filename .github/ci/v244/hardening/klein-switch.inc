            // Only the title thread may replace the process. Don't run the
            // normal restart path: its choice file suppresses SD2 cold resume.
            {
                auto &bus=sd2::bus;
                sd2::Bus::Guard lock(bus.mu);
                if(bus.phase=="editor_pending"){
                    auto arg=bus.editor_args;
                    const auto descriptor=bus.editor_stamp;
                    bus.editor_args.clear();
                    bus.editor_stamp.clear();
                    bus.change("editor_leaving");
                    const auto verify_start=sd2::now();
                    const bool valid=combined244 && !arg.empty() && bus.deadline && bus.window(verify_start) &&
                        pack244==identity232::marker(sandbox_path("/app0")) &&
                        klein244::verified(sandbox_path("/app0"),pack244,descriptor);
                    ps5lm13::log("klein module verified=%d us=%llu",int(valid),
                        (unsigned long long)(sd2::now()-verify_start));
                    const auto m=measure_final();
                    ps5lm13::log("klein phase=lm_leave us=%llu free_B=%llu largest_B=%llu complete=%d",
                        sd2::now(),(unsigned long long)m.free,(unsigned long long)m.largest,
                        int(m.complete && m.valid));
                    log_sink_flush(1000);
                    if(valid && !pack244.empty() && pack244==identity232::marker(sandbox_path("/app0")) &&
                       access(sandbox_path("/app0/klein.bin").c_str(),F_OK)==0 &&
                       !arg.empty() && idle15 && !failed15 && !bus.queued && !bus.inflight &&
                       !bus.saving && ps5lm13::stats().task.load()<0 && !ps5lm::heap_requests_in_flight() &&
                       bus.same_install6() && bus.deadline && bus.window(sd2::now()) && linkSettings.publish_menu6(arg)){
                        if(!bus.window(sd2::now())){
                            linkSettings.failed_menu6(arg);bus.handoff_failed();
                        }else{
                        const char *args[]={arg.c_str(),nullptr};
                        const int rc=sceSystemServiceLoadExec("/app0/klein.bin",args);
                        ps5lm13::log("klein LoadExec returned rc=%d",rc);
                        if(rc==0)for(;;)sceKernelUsleep(100000);
                        linkSettings.failed_menu6(arg);
                        }
                    }
                    bus.handoff_failed();
                    notify("PS5LM: Klein handoff stopped. Check SD2.");
                }
            }
