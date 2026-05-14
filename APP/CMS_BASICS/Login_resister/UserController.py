from __future__ import annotations

from fastapi import APIRouter, Depends, Query, Response, status
from pydantic import BaseModel, EmailStr, Field, model_validator
from sqlalchemy.orm import Session

from APP.CMS_BASICS.Staff.StaffRepository import StaffRepository
from APP.Utils.Api.Pagination import PageResponse, paginateItems
from APP.Utils.Config.SecurityConfig import requireRoles
from APP.Utils.Database.DatabaseConfig import getDbSession
from APP.CMS_BASICS.Student.StudentRepository import StudentRepository
from APP.CMS_BASICS.Teacher.TeacherRepository import TeacherRepository
from APP.CMS_BASICS.Login_resister.UserDTO import UserDTO
from APP.CMS_BASICS.Login_resister.UserRepository import UserRepository
from APP.CMS_BASICS.Login_resister.UserService import UserService

router = APIRouter(prefix="/api/users", tags=["users"], dependencies=[Depends(requireRoles("Admin"))])


class UserMutationRequest(BaseModel):
    loginId: str | None = None
    username: str | None = None
    password: str | None = Field(default=None, min_length=8, max_length=100)
    email: EmailStr | None = None
    role: str
    studentId: int | None = None
    teacherId: int | None = None
    staffId: int | None = None
    accountStatus: str | None = None

    @model_validator(mode="after")
    def normalizeLegacyUsername(self) -> UserMutationRequest:
        if self.loginId is None and self.username is not None:
            self.loginId = self.username
        return self


def getUserService(session: Session = Depends(getDbSession)) -> UserService:
    return UserService(
        session,
        UserRepository(session),
        StudentRepository(session),
        TeacherRepository(session),
        StaffRepository(session),
    )


@router.get("", response_model=list[UserDTO])
def getUsers(
    search: str | None = Query(default=None),
    role: str | None = Query(default=None),
    sortDir: str = Query(default="desc"),
    userService: UserService = Depends(getUserService),
) -> list[UserDTO]:
    return userService.getUsers(search=search, role=role, sortDir=sortDir)


@router.get("/page", response_model=PageResponse[UserDTO])
def getUsersPage(
    search: str | None = Query(default=None),
    role: str | None = Query(default=None),
    sortDir: str = Query(default="desc"),
    page: int = Query(default=1, ge=1),
    pageSize: int = Query(default=25, ge=1, le=100),
    userService: UserService = Depends(getUserService),
) -> PageResponse[UserDTO]:
    return paginateItems(userService.getUsers(search=search, role=role, sortDir=sortDir), page, pageSize)


@router.get("/{userId}", response_model=UserDTO)
def getUser(userId: int, userService: UserService = Depends(getUserService)) -> UserDTO:
    return userService.getUser(userId)


@router.post("", response_model=UserDTO, status_code=status.HTTP_201_CREATED)
def createUser(request: UserMutationRequest, userService: UserService = Depends(getUserService)) -> UserDTO:
    return userService.createUser(request)


@router.put("/{userId}", response_model=UserDTO)
def updateUser(userId: int, request: UserMutationRequest, userService: UserService = Depends(getUserService)) -> UserDTO:
    return userService.updateUser(userId, request)


@router.delete("/{userId}", status_code=status.HTTP_204_NO_CONTENT)
def deleteUser(userId: int, userService: UserService = Depends(getUserService)) -> Response:
    userService.deleteUser(userId)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
