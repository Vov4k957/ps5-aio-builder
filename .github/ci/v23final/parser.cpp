// Offline replay against llama.cpp chat_session and the server's update_chat_msg.
// No model, network, or tool execution. Fixture IDs isolate stream boundaries.
#include "server-task.h"
#include <cassert>
#include <fstream>
#include <iostream>
#include <iterator>
static int sequence=0;
std::string random_string(){return "test";}
std::string gen_tool_call_id(){return "call_"+std::to_string(++sequence);}
int main(int argc,char **argv){
    assert(argc==2);std::ifstream f(argv[1]);assert(f);
    std::string tmpl{std::istreambuf_iterator<char>(f),{}};
    auto t=common_chat_templates_init(nullptr,tmpl);
    common_chat_templates_inputs opts;
    common_chat_msg msg;msg.role="user";msg.content="fixture";
    opts.messages={msg};opts.enable_thinking=true;opts.parallel_tool_calls=true;
    opts.reasoning_format=COMMON_REASONING_FORMAT_AUTO;
    for(std::string name:{"alpha","beta"})
        opts.tools.push_back({name,"stub",R"({"type":"object","properties":{"arg":{"type":"integer"}},"required":["arg"]})"});
    auto call=[](std::string name,int n){return "<tool_call>\n<function="+name+">\n<parameter=arg>\n"+std::to_string(n)+"\n</parameter>\n</function>\n</tool_call>";};
    const std::string answer="trace `end`</think>"+call("alpha",1)+"\n"+call("beta",2);
    common_chat_session fresh(t.get(),nullptr,opts);
    for(int width:{1024,1,2,7,0}){
        sequence=0;
        task_result_state st(fresh);
        std::string seen[2],ids[2],args[2];int names=0;
        for(size_t pos=0;pos<answer.size();){
            size_t step=width?size_t(width):(answer[pos]=='<'?2:1);
            auto piece=answer.substr(pos,step);pos+=piece.size();
            std::vector<common_chat_msg_diff> diff;
            st.update_chat_msg(common_chat_input(piece),pos<answer.size(),diff,true);
            for(auto &d:diff){
                auto i=d.tool_call_index;if(i==std::string::npos)continue;
                assert(i<2);
                if(!d.tool_call_delta.name.empty()){
                    assert(i==size_t(names++));seen[i]=d.tool_call_delta.name;
                    ids[i]=d.tool_call_delta.id;
                }
                args[i]+=d.tool_call_delta.arguments;
            }
        }
        assert(names==2 && st.chat_msg.tool_calls.size()==2);
        for(int i=0;i<2;i++){
            assert(seen[i]==(i?"beta":"alpha") && ids[i]=="call_"+std::to_string(i+1));
            assert(st.chat_msg.tool_calls[i].id==ids[i] && args[i]=="{\"arg\":"+std::to_string(i+1)+"}");
        }
    }
    auto negative=fresh;
    assert(negative.finish(common_chat_input("done</think>print(\"<tool_call>\")")).tool_calls.empty());
    {auto aborted=fresh;aborted.feed(common_chat_input(answer.substr(0,answer.find("</parameter>"))));}
    auto next=fresh;
    assert(next.finish(common_chat_input("done</think>ok")).tool_calls.empty());
    std::cout<<"Two streamed calls, tags, negative and cancel OK\n";
}
