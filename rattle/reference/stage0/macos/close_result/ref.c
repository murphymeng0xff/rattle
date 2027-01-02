#include <unistd.h>
#include <errno.h>
#include <stdio.h>
int main(int argc, char **argv) {
    int bad = argc > 1, fd = bad ? 2147483647 : 1;
    errno = 0;
    int result = close(fd), err = errno;
    fprintf(stderr, "close(%d)=%d errno=%d\n",fd,result,err);
    return bad ? !(result == -1 && err == EBADF) : result != 0;
}
