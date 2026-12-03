/* Minimal host entry point; link to the exact Lua sources in the firmware. */
#include "lua.h"
#include "lauxlib.h"
#include "lualib.h"
#include <stdio.h>

int main(int argc, char **argv)
{
    if (argc != 3)
        return 2;
    lua_State *L = luaL_newstate();
    if (!L)
        return 2;
    luaL_openlibs(L);
    lua_newtable(L);
    lua_pushstring(L, argv[2]);
    lua_rawseti(L, -2, 1);
    lua_setglobal(L, "arg");
    int result = luaL_dofile(L, argv[1]);
    if (result)
        fprintf(stderr, "%s\n", lua_tostring(L, -1));
    lua_close(L);
    return result != LUA_OK;
}
